from datetime import datetime, timezone


def utcnow() -> datetime:
    """Current time as a naive UTC datetime, which is how the database stores it."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
