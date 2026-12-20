from fastapi import APIRouter, Depends, File, Form, Header, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.db import get_session
from app.models import TaskCategory, TaskStatus, TaskType, User
from app.routers.deps import get_current_user, get_storage
from app.schemas.tasks import EventResponse, RejectRequest, TaskResponse
from app.services import photos
from app.services import tasks as task_service
from app.storage import Storage

router = APIRouter(tags=["tasks"])

# Photos never sit in a public folder. Every request is checked against room
# membership, and "no-cache" makes browsers re-check (cheaply, via the ETag).
_HEADERS = {"Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"}


@router.post("/rooms/{room_id}/tasks", response_model=TaskResponse, status_code=201)
def create_task(
    room_id: int,
    photo: UploadFile = File(description="Photo of the chore, JPEG, PNG or WebP, up to 5 MB"),
    category: TaskCategory = Form(),
    task_type: TaskType = Form(default=TaskType.PENDING, alias="type"),
    note: str = Form(default="", max_length=500),
    due_hours: int | None = Form(default=None, description="1 to 72; room default if omitted"),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> TaskResponse:
    task = task_service.create_task(
        session,
        storage,
        room_id,
        user.id,
        photos.read_limited(photo.file),
        category,
        task_type,
        note,
        due_hours,
    )
    return TaskResponse.of(task, utcnow())


@router.get("/rooms/{room_id}/tasks", response_model=list[TaskResponse])
def list_tasks(
    room_id: int,
    status: TaskStatus | None = None,
    mine: bool = False,
    category: TaskCategory | None = None,
    finished_within_days: int | None = Query(default=None, ge=1, le=365),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[TaskResponse]:
    tasks = task_service.list_tasks(
        session,
        room_id,
        user.id,
        status=status,
        mine=mine,
        category=category,
        finished_within_days=finished_within_days,
        limit=limit,
        offset=offset,
    )
    now = utcnow()
    return [TaskResponse.of(task, now) for task in tasks]


@router.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> TaskResponse:
    return TaskResponse.of(task_service.get_task(session, task_id, user.id), utcnow())


@router.get("/tasks/{task_id}/events", response_model=list[EventResponse])
def get_events(
    task_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[EventResponse]:
    events = task_service.list_events(session, task_id, user.id)
    return [EventResponse.of(event) for event in events]


@router.post("/tasks/{task_id}/complete", response_model=TaskResponse)
def complete_task(
    task_id: int,
    photo: UploadFile = File(description="The 'after' photo"),
    verifier_id: int | None = Form(
        default=None, description="Required when the owner cleans it themselves"
    ),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> TaskResponse:
    task = task_service.complete_task(
        session, storage, task_id, user.id, photos.read_limited(photo.file), verifier_id
    )
    return TaskResponse.of(task, utcnow())


@router.post("/tasks/{task_id}/approve", response_model=TaskResponse)
def approve_task(
    task_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> TaskResponse:
    return TaskResponse.of(task_service.approve_task(session, task_id, user.id), utcnow())


@router.post("/tasks/{task_id}/reject", response_model=TaskResponse)
def reject_task(
    task_id: int,
    body: RejectRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> TaskResponse:
    task = task_service.reject_task(session, storage, task_id, user.id, body.reason)
    return TaskResponse.of(task, utcnow())


@router.delete("/tasks/{task_id}", response_model=TaskResponse)
def cancel_task(
    task_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> TaskResponse:
    """Cancelling keeps the task (status 'cancelled'); it is not erased."""
    return TaskResponse.of(task_service.cancel_task(session, task_id, user.id), utcnow())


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
