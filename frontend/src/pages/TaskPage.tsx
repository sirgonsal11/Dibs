import { type FormEvent, useState } from "react";
import { useNavigate, useParams } from "react-router";

import { useMe } from "../api/auth";
import { useMembers, useRoom } from "../api/rooms";
import {
  photoUrl,
  useApproveTask,
  useCancelTask,
  useCompleteTask,
  useRejectTask,
  useTask,
  useTaskEvents,
} from "../api/tasks";
import type { Member, RoomDetail, Task } from "../api/types";
import { PhotoPicker } from "../components/PhotoPicker";
import { categoryLabel } from "../components/TaskCard";
import { Button, ErrorText, Loading, PageHeader, StatusBadge } from "../components/ui";
import { CANCEL_WINDOW_MS, dueText, STATUS_LABEL, timeAgo } from "../lib/format";

export function TaskPage() {
  const taskId = Number(useParams().taskId);
  const { data: me } = useMe();
  const task = useTask(taskId);
  const roomId = task.data?.room_id ?? 0;
  const room = useRoom(roomId);
  const members = useMembers(roomId);

  if (task.isPending) return <Loading />;
  if (task.error) {
    return (
      <main className="py-6">
        <PageHeader title="Task" back="/" backLabel="Your rooms" />
        <ErrorText error={task.error} />
      </main>
    );
  }
  const t = task.data;
  const names = new Map(members.data?.map((m) => [m.user_id, m.display_name]));
  const name = (id: number | null) => (id === null ? "the system" : (names.get(id) ?? "Someone"));

  return (
    <main className="flex flex-1 flex-col gap-5 pb-10">
      <PageHeader title={categoryLabel(t)} back={`/rooms/${t.room_id}`} backLabel={room.data?.name ?? "Room"} />

      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge task={t} />
        <span className="text-sm text-stone-600">
          {name(t.responsible_id)} · {timeAgo(t.created_at)}
        </span>
      </div>
      {t.note && <p className="text-stone-800">{t.note}</p>}
      {dueText(t) && (
        <p className={`text-sm ${t.overdue ? "text-red-700" : "text-stone-600"}`}>{dueText(t)}</p>
      )}
      {t.reject_reason && t.status === "open" && (
        <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Sent back: {t.reject_reason}
        </p>
      )}

      <Photos task={t} />

      {t.status === "pending_review" && (
        <p className="text-sm text-stone-700">
          {name(t.completed_by)} says it is done. {name(t.verifier_id)} needs to check it.
        </p>
      )}

      {me && room.data && members.data && (
        <Actions task={t} meId={me.id} room={room.data} members={members.data} />
      )}

      <Timeline taskId={t.id} name={name} />
    </main>
  );
}

function Photos({ task }: { task: Task }) {
  const items = [
    { kind: "before" as const, shown: task.has_before_photo, label: task.type === "log" ? "Photo" : "Before" },
    { kind: "after" as const, shown: task.has_after_photo, label: "After" },
  ].filter((item) => item.shown);
  if (items.length === 0) return <p className="text-sm text-stone-500">Photos have been removed.</p>;
  return (
    <div className="space-y-3">
      {items.map((item) => (
        <figure key={item.kind}>
          <img
            src={photoUrl(task.id, item.kind)}
            alt={`${item.label} photo`}
            className="w-full rounded-xl bg-stone-200 object-cover"
          />
          <figcaption className="mt-1 text-xs text-stone-500">{item.label}</figcaption>
        </figure>
      ))}
    </div>
  );
}

function Actions({
  task,
  meId,
  room,
  members,
}: {
  task: Task;
  meId: number;
  room: RoomDetail;
  members: Member[];
}) {
  const isAdmin = room.my_role !== "member";
  const canComplete = task.type === "pending" && task.status === "open";
  const canDecide =
    task.status === "pending_review" &&
    (meId === task.verifier_id || (isAdmin && meId !== task.completed_by));
  const withinCancelWindow = Date.now() - new Date(task.created_at).getTime() <= CANCEL_WINDOW_MS;
  const canCancel =
    (meId === task.reporter_id &&
      withinCancelWindow &&
      (task.status === "open" || (task.type === "log" && task.status === "done"))) ||
    (isAdmin && task.status !== "done" && task.status !== "cancelled");

  if (!canComplete && !canDecide && !canCancel) return null;
  return (
    <section className="space-y-4 border-t border-stone-200 pt-4">
      {canComplete && <Complete task={task} meId={meId} room={room} members={members} />}
      {canDecide && <Decide task={task} />}
      {canCancel && <Cancel task={task} />}
    </section>
  );
}

function Complete({
  task,
  meId,
  room,
  members,
}: {
  task: Task;
  meId: number;
  room: RoomDetail;
  members: Member[];
}) {
  const complete = useCompleteTask(task.id);
  const [photo, setPhoto] = useState<File | null>(null);
  const [verifierId, setVerifierId] = useState("");
  const isOwner = meId === task.responsible_id;
  const needsVerifier = isOwner && room.settings.require_verification;
  const candidates = members.filter((m) => m.status === "active" && m.user_id !== task.responsible_id);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!photo) return;
    complete.mutate({ photo, verifierId: needsVerifier ? Number(verifierId) : undefined });
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <h2 className="text-lg font-semibold">{isOwner ? "I cleaned it up" : "I cleaned it for them"}</h2>
      <PhotoPicker label="Photo of the result" file={photo} onChange={setPhoto} />
      {needsVerifier && (
        <div className="space-y-1">
          <label htmlFor="verifier" className="block text-sm font-medium text-stone-700">
            Who should check it?
          </label>
          <select
            id="verifier"
            required
            value={verifierId}
            onChange={(event) => setVerifierId(event.target.value)}
            className="block w-full rounded-lg border border-stone-300 bg-white px-3 py-3 text-base"
          >
            <option value="">Choose a roommate</option>
            {candidates.map((m) => (
              <option key={m.user_id} value={m.user_id}>
                {m.display_name}
              </option>
            ))}
          </select>
        </div>
      )}
      <ErrorText error={complete.error} />
      <Button type="submit" block disabled={complete.isPending || !photo}>
        {complete.isPending ? "Sending…" : "Mark as done"}
      </Button>
    </form>
  );
}

function Decide({ task }: { task: Task }) {
  const approve = useApproveTask(task.id);
  const reject = useRejectTask(task.id);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");

  return (
    <div className="space-y-3">
      <h2 className="text-lg font-semibold">Check it</h2>
      <ErrorText error={approve.error ?? reject.error} />
      {rejecting ? (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            reject.mutate(reason.trim());
          }}
          className="space-y-3"
        >
          <label htmlFor="reason" className="block text-sm font-medium text-stone-700">
            What is still wrong?
          </label>
          <textarea
            id="reason"
            required
            maxLength={500}
            rows={3}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            className="block w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-base"
          />
          <div className="grid grid-cols-2 gap-2">
            <Button variant="secondary" onClick={() => setRejecting(false)}>
              Back
            </Button>
            <Button type="submit" variant="danger" disabled={reject.isPending || !reason.trim()}>
              Send back
            </Button>
          </div>
        </form>
      ) : (
        <div className="grid grid-cols-2 gap-2">
          <Button variant="secondary" onClick={() => setRejecting(true)}>
            Not yet
          </Button>
          <Button disabled={approve.isPending} onClick={() => approve.mutate()}>
            Approve
          </Button>
        </div>
      )}
    </div>
  );
}

function Cancel({ task }: { task: Task }) {
  const cancel = useCancelTask(task.id);
  const navigate = useNavigate();
  const [sure, setSure] = useState(false);

  return (
    <div className="space-y-2">
      <ErrorText error={cancel.error} />
      {sure ? (
        <div className="grid grid-cols-2 gap-2">
          <Button variant="secondary" onClick={() => setSure(false)}>
            Keep it
          </Button>
          <Button
            variant="danger"
            disabled={cancel.isPending}
            onClick={() => cancel.mutate(undefined, { onSuccess: () => navigate(`/rooms/${task.room_id}`) })}
          >
            Yes, cancel
          </Button>
        </div>
      ) : (
        <Button variant="danger" block onClick={() => setSure(true)}>
          Cancel this task
        </Button>
      )}
    </div>
  );
}

function Timeline({ taskId, name }: { taskId: number; name: (id: number | null) => string }) {
  const events = useTaskEvents(taskId);
  if (!events.data?.length) return null;
  return (
    <section className="border-t border-stone-200 pt-4">
      <h2 className="mb-2 text-lg font-semibold">History</h2>
      <ol className="space-y-1.5 text-sm text-stone-700">
        {events.data.map((event) => (
          <li key={event.id}>
            <span className="font-medium">{name(event.actor_id)}</span>{" "}
            {event.from_status === null ? "posted it" : `marked it ${STATUS_LABEL[event.to_status].toLowerCase()}`}{" "}
            <span className="text-stone-500">· {timeAgo(event.at)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
