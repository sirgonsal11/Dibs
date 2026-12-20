from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer

# The database holds naive UTC; clients should always see it marked as UTC.
UtcDatetime = Annotated[
    datetime,
    PlainSerializer(
        lambda value: value.replace(tzinfo=timezone.utc).isoformat(), when_used="json"
    ),
]
