"""Where photo files live. Callers use only this interface, so swapping in an
S3-compatible bucket later means writing one more class."""

from typing import Protocol


class Storage(Protocol):
    def save(self, data: bytes, extension: str = "jpg") -> str:
        """Stores the bytes under a new random name and returns that name (the key)."""

    def read(self, key: str) -> bytes:
        """The stored bytes. Raises FileNotFoundError if there is no such key."""

    def delete(self, key: str) -> None:
        """Removes the file. A key that does not exist is not an error."""
