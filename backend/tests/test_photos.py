from io import BytesIO

import pytest
from PIL import Image

from app.errors import InvalidPhoto
from app.services import photos
from app.storage import LocalStorage
from tests.helpers import make_room, make_task

GPS_IFD = 0x8825
ORIENTATION = 0x0112


def image_bytes(fmt: str = "JPEG", size=(64, 48), mode: str = "RGB", exif=None) -> bytes:
    image = Image.new(mode, size, "red" if mode != "1" else 1)
    output = BytesIO()
    options = {"exif": exif} if exif is not None else {}
    image.save(output, fmt, **options)
    return output.getvalue()


def decode(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


# --- cleaning and validating uploads ---------------------------------------


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_valid_images_are_accepted_and_become_jpeg(fmt: str) -> None:
    cleaned = photos.clean_photo(image_bytes(fmt))

    image = decode(cleaned)
    assert image.format == "JPEG"
    assert image.size == (64, 48)


def test_exif_metadata_including_gps_is_stripped() -> None:
    exif = Image.Exif()
    exif[0x010F] = "TestCam"
    gps = exif.get_ifd(GPS_IFD)
    gps[1], gps[2] = "N", (37.0, 25.0, 19.0)
    gps[3], gps[4] = "W", (122.0, 5.0, 6.0)
    original = image_bytes("JPEG", exif=exif)
    assert decode(original).getexif().get_ifd(GPS_IFD), "test image should carry GPS"

    cleaned = decode(photos.clean_photo(original))

    assert len(cleaned.getexif()) == 0
    assert "exif" not in cleaned.info


def test_camera_rotation_is_applied_before_metadata_is_dropped() -> None:
    exif = Image.Exif()
    exif[ORIENTATION] = 6  # the camera says: turn this a quarter turn
    original = image_bytes("JPEG", size=(40, 20), exif=exif)

    cleaned = decode(photos.clean_photo(original))

    assert cleaned.size == (20, 40)


def test_transparent_images_are_flattened_onto_white() -> None:
    image = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    output = BytesIO()
    image.save(output, "PNG")

    cleaned = decode(photos.clean_photo(output.getvalue())).convert("RGB")

    assert min(cleaned.getpixel((5, 5))) > 240


def test_large_images_are_scaled_down() -> None:
    cleaned = decode(photos.clean_photo(image_bytes("PNG", size=(4000, 1000))))

    assert cleaned.size == (photos.MAX_SIDE, 512)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"just some text",
        b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
        image_bytes("GIF", mode="P"),
        image_bytes("BMP"),
        image_bytes("JPEG")[:100],  # cut off partway
    ],
    ids=["empty", "text", "svg", "gif", "bmp", "truncated"],
)
def test_bad_files_are_rejected(data: bytes) -> None:
    with pytest.raises(InvalidPhoto):
        photos.clean_photo(data)


def test_files_over_5_mb_are_rejected() -> None:
    with pytest.raises(InvalidPhoto, match="5 MB"):
        photos.clean_photo(b"x" * (photos.MAX_BYTES + 1))


def test_an_image_with_too_many_pixels_is_rejected() -> None:
    # Tiny to upload, enormous to decode.
    side = 8000
    assert side * side > photos.MAX_PIXELS
    data = image_bytes("PNG", size=(side, side), mode="1")
    assert len(data) < photos.MAX_BYTES

    with pytest.raises(InvalidPhoto, match="pixels"):
        photos.clean_photo(data)


def test_a_wrong_file_name_or_type_does_not_matter() -> None:
    # A PNG is judged as a PNG however the client labels it.
    assert decode(photos.clean_photo(image_bytes("PNG"))).format == "JPEG"


def test_read_limited_stops_at_the_limit() -> None:
    assert photos.read_limited(BytesIO(b"abc")) == b"abc"

    with pytest.raises(InvalidPhoto, match="5 MB"):
        photos.read_limited(BytesIO(b"x" * (photos.MAX_BYTES + 1)))


# --- storage ---------------------------------------------------------------


def test_storage_saves_under_a_random_name(storage: LocalStorage) -> None:
    first = storage.save(b"one")
    second = storage.save(b"two")

    assert first != second
    assert first.endswith(".jpg") and len(first) == 36
    assert storage.read(first) == b"one"
    assert [p.name for p in storage.root.iterdir() if p.suffix == ".part"] == []


def test_storage_delete_is_idempotent(storage: LocalStorage) -> None:
    key = storage.save(b"data")

    storage.delete(key)
    storage.delete(key)

    with pytest.raises(FileNotFoundError):
        storage.read(key)


@pytest.mark.parametrize("key", ["../secret.jpg", "a/b.jpg", "..", "name.jpg", ""])
def test_storage_refuses_keys_it_did_not_make(storage: LocalStorage, key: str) -> None:
    with pytest.raises(ValueError):
        storage.read(key)
    with pytest.raises(ValueError):
        storage.delete(key)


def test_store_photo_saves_the_cleaned_version(storage: LocalStorage) -> None:
    key = photos.store_photo(storage, image_bytes("PNG"))

    assert decode(storage.read(key)).format == "JPEG"


# --- serving photos --------------------------------------------------------


@pytest.fixture
def task_with_photos(tree, session, storage: LocalStorage):
    before = photos.store_photo(storage, image_bytes("PNG", size=(30, 20)))
    after = photos.store_photo(storage, image_bytes("JPEG", size=(31, 21)))
    task = make_task(session, tree.room_id, tree.ids["Mia"], before, after)
    return task


def test_members_can_view_both_photos(tree, task_with_photos, storage) -> None:
    for name in ("Mia", "Ada", "Owen"):
        client = tree.clients[name]
        for kind, key in (
            ("before", task_with_photos.before_photo),
            ("after", task_with_photos.after_photo),
        ):
            response = client.get(f"/tasks/{task_with_photos.id}/photo/{kind}")

            assert response.status_code == 200
            assert response.headers["content-type"] == "image/jpeg"
            assert response.headers["x-content-type-options"] == "nosniff"
            assert response.headers["cache-control"] == "private, no-cache"
            assert response.content == storage.read(key)


def test_photos_support_conditional_requests(tree, task_with_photos) -> None:
    mia = tree.clients["Mia"]
    url = f"/tasks/{task_with_photos.id}/photo/before"
    etag = mia.get(url).headers["etag"]

    response = mia.get(url, headers={"If-None-Match": etag})

    assert response.status_code == 304
    assert response.content == b""


def test_outsiders_get_404(tree, task_with_photos, make_client) -> None:
    zed = make_client("Zed")
    make_room(zed, "Other flat")

    assert zed.get(f"/tasks/{task_with_photos.id}/photo/before").status_code == 404


def test_pending_members_get_404(tree, task_with_photos) -> None:
    response = tree.clients["Ned"].get(f"/tasks/{task_with_photos.id}/photo/before")

    assert response.status_code == 404


def test_removed_members_lose_access(tree, task_with_photos) -> None:
    tree.clients["Owen"].delete(f"/rooms/{tree.room_id}/members/{tree.ids['Mia']}")

    response = tree.clients["Mia"].get(f"/tasks/{task_with_photos.id}/photo/before")

    assert response.status_code == 404


def test_unknown_task_gives_404(tree) -> None:
    assert tree.clients["Mia"].get("/tasks/999999/photo/before").status_code == 404


def test_a_missing_photo_gives_404(tree, session, storage) -> None:
    task = make_task(session, tree.room_id, tree.ids["Mia"], storage.save(b"x"), None)

    assert tree.clients["Mia"].get(f"/tasks/{task.id}/photo/after").status_code == 404


def test_a_deleted_file_gives_404(tree, task_with_photos, storage) -> None:
    storage.delete(task_with_photos.before_photo)

    response = tree.clients["Mia"].get(f"/tasks/{task_with_photos.id}/photo/before")

    assert response.status_code == 404


def test_only_before_and_after_are_valid(tree, task_with_photos) -> None:
    response = tree.clients["Mia"].get(f"/tasks/{task_with_photos.id}/photo/middle")

    assert response.status_code == 422


def test_photos_require_login(client) -> None:
    assert client.get("/tasks/1/photo/before").status_code == 401
