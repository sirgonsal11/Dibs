from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import MYSQL_OPTIONS, Base


class Invite(Base):
    __tablename__ = "invites"
    __table_args__ = MYSQL_OPTIONS

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), index=True
    )
    # Binary collation: tokens are case-sensitive.
    token: Mapped[str] = mapped_column(String(64, collation="ascii_bin"), unique=True)
    # Unique only among active invites, which the invite service enforces.
    code: Mapped[str] = mapped_column(String(6), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    max_uses: Mapped[int | None]
    uses: Mapped[int] = mapped_column(server_default=text("0"))
    revoked: Mapped[bool] = mapped_column(server_default=text("0"))
