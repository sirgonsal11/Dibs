"""Initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-20
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}
TASK_STATUSES = "'open', 'pending_review', 'done', 'cancelled'"


def _id() -> sa.Column:
    return sa.Column("id", sa.Integer, primary_key=True)


def _now(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime, nullable=False, server_default=sa.func.now())


def _fk(table: str, column: str, target: str, ondelete: str | None = None):
    return sa.ForeignKeyConstraint(
        [column], [target], name=op.f(f"fk_{table}_{column}"), ondelete=ondelete
    )


def _check(table: str, name: str, column: str, values: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"{column} IN ({values})", name=op.f(f"ck_{table}_{name}"))


def _index(table: str, *columns: str) -> None:
    op.create_index(op.f(f"ix_{table}_{'_'.join(columns)}"), table, list(columns))


def upgrade() -> None:
    op.create_table(
        "users",
        _id(),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
        **OPTIONS,
    )

    op.create_table(
        "rooms",
        _id(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("created_by", sa.Integer, nullable=False),
        _now("created_at"),
        _fk("rooms", "created_by", "users.id"),
        **OPTIONS,
    )
    _index("rooms", "created_by")

    op.create_table(
        "room_settings",
        sa.Column("room_id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("due_hours", sa.Integer, nullable=False, server_default=sa.text("24")),
        sa.Column("retention_days", sa.Integer, nullable=False, server_default=sa.text("7")),
        sa.Column("require_verification", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("auto_approve_hours", sa.Integer, nullable=False, server_default=sa.text("24")),
        sa.Column("join_approval", sa.Boolean, nullable=False, server_default=sa.text("0")),
        _fk("room_settings", "room_id", "rooms.id", "CASCADE"),
        **OPTIONS,
    )

    op.create_table(
        "memberships",
        sa.Column("room_id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("user_id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("promoted_by", sa.Integer),
        _now("joined_at"),
        sa.Column("status", sa.String(20), nullable=False),
        _fk("memberships", "room_id", "rooms.id", "CASCADE"),
        _fk("memberships", "user_id", "users.id"),
        _fk("memberships", "promoted_by", "users.id"),
        _check("memberships", "role", "role", "'owner', 'admin', 'member'"),
        _check("memberships", "status", "status", "'active', 'pending'"),
        **OPTIONS,
    )
    _index("memberships", "user_id")
    _index("memberships", "promoted_by")

    op.create_table(
        "invites",
        _id(),
        sa.Column("room_id", sa.Integer, nullable=False),
        sa.Column("token", sa.String(64, collation="ascii_bin"), nullable=False),
        sa.Column("code", sa.String(6), nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("max_uses", sa.Integer),
        sa.Column("uses", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("revoked", sa.Boolean, nullable=False, server_default=sa.text("0")),
        _fk("invites", "room_id", "rooms.id", "CASCADE"),
        sa.UniqueConstraint("token", name=op.f("uq_invites_token")),
        **OPTIONS,
    )
    _index("invites", "room_id")
    _index("invites", "code")

    op.create_table(
        "tasks",
        _id(),
        sa.Column("room_id", sa.Integer, nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("note", sa.String(500), nullable=False, server_default=""),
        sa.Column("reporter_id", sa.Integer, nullable=False),
        sa.Column("responsible_id", sa.Integer, nullable=False),
        sa.Column("before_photo", sa.String(255)),
        _now("created_at"),
        sa.Column("due_at", sa.DateTime),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("completed_by", sa.Integer),
        sa.Column("verifier_id", sa.Integer),
        sa.Column("after_photo", sa.String(255)),
        sa.Column("completed_at", sa.DateTime),
        sa.Column("resolved_at", sa.DateTime),
        sa.Column("reject_reason", sa.String(500)),
        _fk("tasks", "room_id", "rooms.id", "CASCADE"),
        _fk("tasks", "reporter_id", "users.id"),
        _fk("tasks", "responsible_id", "users.id"),
        _fk("tasks", "completed_by", "users.id"),
        _fk("tasks", "verifier_id", "users.id"),
        _check("tasks", "type", "type", "'pending', 'log'"),
        _check("tasks", "category", "category", "'dishes', 'laundry', 'vacuum', 'trash', 'custom'"),
        _check("tasks", "status", "status", TASK_STATUSES),
        **OPTIONS,
    )
    _index("tasks", "room_id", "status", "due_at")
    for column in ("reporter_id", "responsible_id", "completed_by", "verifier_id"):
        _index("tasks", column)

    op.create_table(
        "task_events",
        _id(),
        sa.Column("task_id", sa.Integer, nullable=False),
        sa.Column("actor_id", sa.Integer),
        sa.Column("from_status", sa.String(20)),
        sa.Column("to_status", sa.String(20), nullable=False),
        _now("at"),
        _fk("task_events", "task_id", "tasks.id", "CASCADE"),
        _fk("task_events", "actor_id", "users.id"),
        _check("task_events", "from_status", "from_status", TASK_STATUSES),
        _check("task_events", "to_status", "to_status", TASK_STATUSES),
        **OPTIONS,
    )
    _index("task_events", "task_id")
    _index("task_events", "actor_id")

    op.create_table(
        "notifications",
        _id(),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("kind", sa.String(50), nullable=False),
        sa.Column("task_id", sa.Integer),
        _now("created_at"),
        sa.Column("read_at", sa.DateTime),
        _fk("notifications", "user_id", "users.id", "CASCADE"),
        _fk("notifications", "task_id", "tasks.id", "CASCADE"),
        **OPTIONS,
    )
    _index("notifications", "user_id", "read_at")
    _index("notifications", "task_id")


def downgrade() -> None:
    # Children first. Dropping a table drops its indexes and constraints.
    for table in (
        "notifications",
        "task_events",
        "tasks",
        "invites",
        "memberships",
        "room_settings",
        "rooms",
        "users",
    ):
        op.drop_table(table)
