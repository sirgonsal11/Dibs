import os
import re
import uuid
from pathlib import Path

# Keys we create ourselves: 32 hex characters and a short extension.
_KEY = re.compile(r"^[0-9a-f]{32}\.[a-z]{2,5}$")


class LocalStorage:
    """Photos as files in one folder. Never served as a public static folder."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        if not _KEY.match(key):
            raise ValueError(f"Invalid storage key: {key!r}")
        return self.root / key

    def save(self, data: bytes, extension: str = "jpg") -> str:
        key = f"{uuid.uuid4().hex}.{extension}"
        path = self._path(key)
        # Write to a temporary name first so a reader never sees half a file.
        temporary = path.with_suffix(".part")
        temporary.write_bytes(data)
        os.replace(temporary, path)
        return key

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)
