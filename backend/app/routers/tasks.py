from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User
from app.routers.deps import get_current_user, get_storage
from app.services import photos
from app.storage import Storage

router = APIRouter(tags=["tasks"])

# Photos never sit in a public folder. Every request is checked against room
# membership, and "no-cache" makes browsers re-check (cheaply, via the ETag).
_HEADERS = {"Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"}


@router.get(
    "/tasks/{task_id}/photo/{kind}",
    response_class=Response,
    responses={200: {"content": {photos.CONTENT_TYPE: {}}}},
)
def get_photo(
    task_id: int,
    kind: photos.PhotoKind,
    if_none_match: str | None = Header(default=None),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> Response:
    key, data = photos.get_task_photo(session, storage, task_id, kind, user.id)
    etag = f'"{key}"'
    headers = {**_HEADERS, "ETag": etag}
    if if_none_match == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=data, media_type=photos.CONTENT_TYPE, headers=headers)
