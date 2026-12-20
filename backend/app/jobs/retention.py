import logging
from datetime import datetime

from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session

from app.models import RoomSettings, Task, TaskStatus
from app.storage import Storage

logger = logging.getLogger(__name__)

BATCH = 500


def purge_expired_photos(session: Session, storage: Storage, now: datetime) -> int:
    """Deletes the photo files of done and cancelled tasks older than the room's
    retention days. The task rows stay, so stats remain accurate; they just lose
    their photos. Returns how many files it deleted."""
    expired = session.scalars(
        select(Task)
        .join(RoomSettings, RoomSettings.room_id == Task.room_id)
        .where(
            Task.status.in_([TaskStatus.DONE, TaskStatus.CANCELLED]),
            Task.resolved_at.is_not(None),
            (Task.before_photo.is_not(None)) | (Task.after_photo.is_not(None)),
            func.timestampadd(
                literal_column("DAY"), RoomSettings.retention_days, Task.resolved_at
            )
            <= now,
        )
        .order_by(Task.id)
        .limit(BATCH)
    ).all()

    keys = []
    for task in expired:
        keys += [key for key in (task.before_photo, task.after_photo) if key is not None]
        task.before_photo = task.after_photo = None
    # Forget the paths first: a file we failed to delete is only an orphan, while
    # a path to a deleted file would be a broken link.
    session.commit()

    deleted = 0
    for key in keys:
        try:
            storage.delete(key)
            deleted += 1
        except OSError:
            logger.warning("Could not delete photo %s", key, exc_info=True)
    return deleted
