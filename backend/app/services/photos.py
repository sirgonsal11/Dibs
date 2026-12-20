"""Checking, cleaning and storing photos, and serving them to room members."""

from io import BytesIO
from typing import BinaryIO, Literal

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.errors import InvalidPhoto, NotFound
from app.models import Task
from app.services import permissions
from app.storage import Storage

MAX_BYTES = 5 * 1024 * 1024
# Refuses images that are small to upload but huge to decode.
MAX_PIXELS = 50_000_000
# Stored photos are scaled down to fit in this many pixels on the longest side.
MAX_SIDE = 2048
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
CONTENT_TYPE = "image/jpeg"

PhotoKind = Literal["before", "after"]


def read_limited(file: BinaryIO) -> bytes:
    """Reads an upload without ever holding more than the limit (plus one byte)."""
    data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise InvalidPhoto("Photo must be 5 MB or smaller")
    return data


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA", "P"):
        # Transparent areas become white rather than black.
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def clean_photo(data: bytes) -> bytes:
    """Validates an upload and returns a fresh JPEG.

    The type is judged from the bytes, never from the file name or the
    client's claim. Re-encoding drops all metadata, including GPS location.
    """
    if not data:
        raise InvalidPhoto("The photo is empty")
    if len(data) > MAX_BYTES:
        raise InvalidPhoto("Photo must be 5 MB or smaller")

    try:
        with Image.open(BytesIO(data)) as opened:
            if opened.format not in ALLOWED_FORMATS:
                raise InvalidPhoto("Photo must be a JPEG, PNG or WebP image")
            if opened.width * opened.height > MAX_PIXELS:
                raise InvalidPhoto("Photo has too many pixels")
            # Turn the camera's rotation flag into real rotation before it is lost.
            image = ImageOps.exif_transpose(opened)
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            image = _flatten_to_rgb(image)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise InvalidPhoto("That file is not a readable image") from None

    output = BytesIO()
    image.save(output, "JPEG", quality=85, optimize=True)
    return output.getvalue()


def store_photo(storage: Storage, data: bytes) -> str:
    """Cleans the upload and saves it. Returns the key to keep in the database."""
    return storage.save(clean_photo(data), "jpg")


def get_task_photo(
    session: Session,
    storage: Storage,
    task_id: int,
    kind: PhotoKind,
    user_id: int,
) -> tuple[str, bytes]:
    """The photo's key and bytes, for an active member of the task's room only."""
    task = session.get(Task, task_id)
    if task is None:
        raise NotFound("Task not found")
    permissions.require_member(session, task.room_id, user_id)

    key = task.before_photo if kind == "before" else task.after_photo
    if key is None:
        raise NotFound("Photo not found")
    try:
        return key, storage.read(key)
    except FileNotFoundError:
        raise NotFound("Photo not found") from None
