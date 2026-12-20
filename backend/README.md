# Dibs backend

FastAPI, SQLAlchemy 2.0, Alembic and MySQL 8. Roommates post a photo of a chore they are putting off; a second person verifies it once it is done.

## Run it

From the repository root, with Docker Desktop running:

```powershell
docker compose up -d --build --wait
```

The API is at http://localhost:8000 and the interactive docs at http://localhost:8000/docs. Migrations run automatically when the container starts.

## Try the whole loop

Fill a demo flat (four people, one of every task state):

```powershell
docker compose exec backend python seed.py
```

Then open http://localhost:8000/docs, run `POST /auth/login` with `alex@example.com` and `demo-password`, and try the other routes. The other demo accounts are `blake@`, `casey@` and `dana@example.com`, with the same password. These accounts are for local use only.

`python seed.py --reset` removes the demo flat and rebuilds it.

A walk through the loop as Casey and Alex (log in as one, then the other; the docs page keeps one login at a time):

1. Casey: `POST /rooms/{id}/tasks` with a photo, category `dishes`.
2. Casey: `POST /tasks/{id}/complete` with an "after" photo and `verifier_id` set to Alex.
3. Alex: `GET /notifications` shows `review_requested`. `POST /tasks/{id}/approve`.
4. Anyone: `GET /rooms/{id}/stats` and `GET /tasks/{id}/events`.

## Tests

Tests use the `dibs_test` database in the same MySQL container. From `backend/`:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

Services are tested directly, and the API through a test client. Every test runs in a transaction that is rolled back.

## How it is organised

```
app/
  routers/    thin: parse the request, call a service, shape the response
  services/   all the rules (auth, rooms, invites, members, permissions,
              tasks, photos, notifications, stats)
  models/     the tables
  schemas/    request and response shapes
  storage/    where photos live (local disk now; an S3 class can slot in)
  jobs/       reminders, auto-approve and retention, plus the scheduler
alembic/      migrations
seed.py       the demo flat
```

## Rules worth knowing

- **Roles.** The room's creator is its owner for good; there is no ownership transfer. Admins and the owner manage invites and settings. Any admin can remove a plain member. Between admins, the promotion tree decides: an admin can demote or remove only admins beneath them, found with one recursive query in `services/permissions.py`.
- **Tasks.** One function in `services/tasks.py` changes a status, checks the move is allowed and writes the history row (`task_events`). `overdue` is worked out from the due time, not stored.
- **Two ways to close a task.** The owner cleans it and names a verifier, or someone else cleans it and the owner verifies. Admins may step in to approve or reject, but never on work they did themselves.
- **Photos** are re-encoded (which strips location data), stored under random names and served only to members of the room.
- **Errors.** 401 not logged in, 403 not allowed, 404 not found (also for rooms you are not in), 409 wrong state, 422 invalid input.
- **Times** are stored in UTC and sent with a UTC marker.

## Background jobs

Run inside the API process with APScheduler. Each job is a plain function taking a session and the current time, which is how the tests drive them.

| Job | When | What it does |
| --- | --- | --- |
| reminders | every 5 minutes | Notifies a task's owner halfway to its due time and again when it is overdue, once each |
| auto-approve | every 5 minutes | Approves a task whose verifier has not answered within the room's window, as the system |
| retention | daily, 03:00 UTC | Deletes photos of finished tasks older than the room's retention days. The task records stay, so stats stay accurate |

## Settings

Read from environment variables, or `backend/.env`:

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | local MySQL `dibs` | The app's database |
| `TEST_DATABASE_URL` | local MySQL `dibs_test` | Must end in `_test` |
| `JWT_SECRET` | random per start | Signs login cookies; set it so restarts keep people logged in |
| `STORAGE_DIR` | `data/photos` | Where photos are kept |
| `COOKIE_SECURE` | `false` | Set `true` wherever the site is served over HTTPS |
| `SCHEDULER_ENABLED` | `true` | Turns the background jobs off |
