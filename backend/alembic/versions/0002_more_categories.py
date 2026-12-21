"""More task categories

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

OLD = ("dishes", "laundry", "vacuum", "trash", "custom")
NEW = OLD[:-1] + ("bathroom", "kitchen", "cooking", "groceries", "floors", "tidying", "custom")


def _replace_check(values: tuple[str, ...]) -> None:
    listed = ", ".join(f"'{value}'" for value in values)
    op.drop_constraint(op.f("ck_tasks_category"), "tasks", type_="check")
    op.create_check_constraint(op.f("ck_tasks_category"), "tasks", f"category IN ({listed})")


def upgrade() -> None:
    _replace_check(NEW)


def downgrade() -> None:
    # Tasks in a category the old schema does not know become "custom".
    kept = ", ".join(f"'{value}'" for value in OLD)
    op.execute(sa.text(f"UPDATE tasks SET category = 'custom' WHERE category NOT IN ({kept})"))
    _replace_check(OLD)
