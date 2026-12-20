import { useState } from "react";
import { Link, useParams } from "react-router";

import { useMe } from "../api/auth";
import { useMembers, useRoom } from "../api/rooms";
import { useTasks } from "../api/tasks";
import type { TaskStatus } from "../api/types";
import { TaskCard } from "../components/TaskCard";
import { ErrorText, Loading, PageHeader } from "../components/ui";

const FILTERS: { label: string; status?: TaskStatus }[] = [
  { label: "All" },
  { label: "Open", status: "open" },
  { label: "To review", status: "pending_review" },
  { label: "Done", status: "done" },
];

export function RoomPage() {
  const roomId = Number(useParams().roomId);
  const { data: me } = useMe();
  const room = useRoom(roomId);
  const members = useMembers(roomId);
  const [filter, setFilter] = useState(0);
  const [mine, setMine] = useState(false);
  const tasks = useTasks(roomId, { status: FILTERS[filter].status, mine });

  if (room.isPending) return <Loading />;
  if (room.error) {
    return (
      <main className="py-6">
        <PageHeader title="Room" back="/" backLabel="Your rooms" />
        <ErrorText error={room.error} />
      </main>
    );
  }

  const names = new Map(members.data?.map((m) => [m.user_id, m.display_name]));
  const isAdmin = room.data.my_role !== "member";

  return (
    <main className="flex flex-1 flex-col pb-24">
      <PageHeader
        title={room.data.name}
        back="/"
        backLabel="Your rooms"
        action={
          isAdmin && (
            <Link to={`/rooms/${roomId}/invite`} className="text-sm font-medium text-teal-700">
              Invite
            </Link>
          )
        }
      />

      <nav aria-label="Room" className="mb-4 flex gap-4 text-sm font-medium text-teal-700">
        <Link to={`/rooms/${roomId}/members`}>Members</Link>
        <Link to={`/rooms/${roomId}/stats`}>Stats</Link>
        <Link to={`/rooms/${roomId}/settings`}>Settings</Link>
      </nav>

      <div className="mb-3 flex flex-wrap items-center gap-2">
        {FILTERS.map((item, index) => (
          <button
            key={item.label}
            type="button"
            aria-pressed={filter === index}
            onClick={() => setFilter(index)}
            className={`rounded-full px-3 py-1.5 text-sm font-medium ${
              filter === index ? "bg-teal-700 text-white" : "bg-stone-200 text-stone-700"
            }`}
          >
            {item.label}
          </button>
        ))}
        <label className="ml-auto flex items-center gap-1.5 text-sm text-stone-700">
          <input type="checkbox" checked={mine} onChange={(event) => setMine(event.target.checked)} />
          Mine
        </label>
      </div>

      {tasks.isPending && <Loading />}
      <ErrorText error={tasks.error} />
      {tasks.data?.length === 0 && (
        <p className="py-8 text-center text-stone-600">
          Nothing here yet. {me && "Post a chore with the button below."}
        </p>
      )}
      <ul className="space-y-2">
        {tasks.data?.map((task) => (
          <TaskCard key={task.id} task={task} owner={names.get(task.responsible_id) ?? "Someone"} />
        ))}
      </ul>

      <div className="fixed inset-x-0 bottom-0 mx-auto flex max-w-md justify-end px-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
        <Link
          to={`/rooms/${roomId}/new`}
          className="rounded-full bg-teal-700 px-5 py-3 font-semibold text-white shadow-lg active:bg-teal-800"
        >
          + Post a chore
        </Link>
      </div>
    </main>
  );
}
