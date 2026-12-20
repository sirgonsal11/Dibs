"""Per-member statistics for a room.

Definitions (cancelled tasks never count; "own" means the task's responsible
person, who is also the poster in v1):

- posted: tasks they posted, including log entries.
- did_myself: their own tasks that they completed themselves.
- done_for_me: their own tasks that someone else completed.
- did_for_others: tasks of someone else that they completed.
- avg_resolve_seconds: average time from posting to done over their finished
  tasks that needed doing (log entries are done at once, so they are left out).
- overdue: their tasks that are open right now and past due.

Only resolved (done) tasks count as "did"; work still waiting for review does not.
"""

from datetime import datetime

from sqlalchemy import Integer, case, func, literal_column, select
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.models import Membership, MembershipStatus, Task, TaskStatus, TaskType, User
from app.services import permissions


def room_stats(
    session: Session, room_id: int, user_id: int, now: datetime | None = None
) -> list[dict]:
    permissions.require_member(session, room_id, user_id)
    now = now or utcnow()

    live = (Task.room_id == room_id, Task.status != TaskStatus.CANCELLED)
    done = Task.status == TaskStatus.DONE
    mine_done_by_me = done & (Task.completed_by == Task.responsible_id)
    mine_done_by_other = done & (Task.completed_by != Task.responsible_id)

    def count_where(condition):
        return func.coalesce(func.sum(case((condition, 1), else_=0)), 0).cast(Integer)

    own = {
        row.user_id: row
        for row in session.execute(
            select(
                Task.responsible_id.label("user_id"),
                func.count().label("posted"),
                count_where(mine_done_by_me).label("did_myself"),
                count_where(mine_done_by_other).label("done_for_me"),
                count_where(
                    (Task.status == TaskStatus.OPEN) & (Task.due_at < now)
                ).label("overdue"),
                func.avg(
                    case(
                        (
                            done & (Task.type == TaskType.PENDING),
                            func.timestampdiff(
                                literal_column("SECOND"), Task.created_at, Task.resolved_at
                            ),
                        )
                    )
                ).label("avg_resolve_seconds"),
            )
            .where(*live)
            .group_by(Task.responsible_id)
        )
    }
    for_others = {
        row.user_id: row.count
        for row in session.execute(
            select(Task.completed_by.label("user_id"), func.count().label("count"))
            .where(*live, done, Task.completed_by != Task.responsible_id)
            .group_by(Task.completed_by)
        )
    }

    members = session.execute(
        select(User.id, User.display_name)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.room_id == room_id, Membership.status == MembershipStatus.ACTIVE)
        .order_by(User.display_name, User.id)
    )
    stats = []
    for member_id, display_name in members:
        row = own.get(member_id)
        average = row.avg_resolve_seconds if row else None
        stats.append(
            {
                "user_id": member_id,
                "display_name": display_name,
                "posted": row.posted if row else 0,
                "did_myself": row.did_myself if row else 0,
                "done_for_me": row.done_for_me if row else 0,
                "did_for_others": for_others.get(member_id, 0),
                "avg_resolve_seconds": None if average is None else round(float(average)),
                "overdue": row.overdue if row else 0,
            }
        )
    return stats
