from sqlalchemy import ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import MYSQL_OPTIONS, Base


class RoomSettings(Base):
    __tablename__ = "room_settings"
    __table_args__ = MYSQL_OPTIONS

    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True
    )
    due_hours: Mapped[int] = mapped_column(server_default=text("24"))
    retention_days: Mapped[int] = mapped_column(server_default=text("7"))
    require_verification: Mapped[bool] = mapped_column(server_default=text("1"))
    auto_approve_hours: Mapped[int] = mapped_column(server_default=text("24"))
    join_approval: Mapped[bool] = mapped_column(server_default=text("0"))
