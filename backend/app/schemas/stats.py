from pydantic import BaseModel


class MemberStats(BaseModel):
    """A neutral record of what happened. Deliberately not a ranking."""

    user_id: int
    display_name: str
    posted: int
    did_myself: int
    done_for_me: int
    did_for_others: int
    # None until the person has a finished task to average.
    avg_resolve_seconds: int | None
    overdue: int
