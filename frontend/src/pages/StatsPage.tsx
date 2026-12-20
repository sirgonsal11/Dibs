import { useParams } from "react-router";

import { useRoom, useStats } from "../api/rooms";
import { ErrorText, Loading, PageHeader } from "../components/ui";
import { duration } from "../lib/format";

export function StatsPage() {
  const roomId = Number(useParams().roomId);
  const room = useRoom(roomId);
  const stats = useStats(roomId);
  const back = { back: `/rooms/${roomId}`, backLabel: room.data?.name ?? "Room" };

  return (
    <main className="flex flex-1 flex-col gap-4 pb-8">
      <PageHeader title="Stats" {...back} />
      <p className="text-sm text-stone-600">A record of what has happened in this room.</p>
      {stats.isPending && <Loading />}
      <ErrorText error={stats.error} />
      <ul className="space-y-3">
        {stats.data?.map((person) => (
          <li
            key={person.user_id}
            aria-label={person.display_name}
            className="rounded-xl border border-stone-200 bg-white p-4"
          >
            <h2 className="font-semibold">{person.display_name}</h2>
            <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
              <Stat label="Posted" value={person.posted} />
              <Stat label="Did it themselves" value={person.did_myself} />
              <Stat label="Done for them" value={person.done_for_me} />
              <Stat label="Did for others" value={person.did_for_others} />
              <Stat label="Average time to resolve" value={duration(person.avg_resolve_seconds)} />
              <Stat label="Overdue now" value={person.overdue} />
            </dl>
          </li>
        ))}
      </ul>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div>
      <dt className="text-stone-600">{label}</dt>
      <dd className="text-lg font-semibold">{value}</dd>
    </div>
  );
}
