import { type FormEvent, useState } from "react";
import { useNavigate, useParams } from "react-router";

import { useDeleteRoom, useRoom, useUpdateSettings } from "../api/rooms";
import type { RoomDetail, RoomSettings } from "../api/types";
import { Field } from "../components/Field";
import { Button, ErrorText, Loading, PageHeader } from "../components/ui";

const NUMBERS = [
  { key: "due_hours", label: "Due window after posting (hours)", min: 1, max: 72 },
  { key: "auto_approve_hours", label: "Auto-approve after no response (hours)", min: 1, max: 168 },
  { key: "retention_days", label: "Days to keep finished task photos", min: 1, max: 365 },
] as const;

export function SettingsPage() {
  const roomId = Number(useParams().roomId);
  const room = useRoom(roomId);
  if (room.isPending) return <Loading />;
  if (room.error) {
    return (
      <main className="py-6">
        <PageHeader title="Settings" back={`/rooms/${roomId}`} backLabel="Room" />
        <ErrorText error={room.error} />
      </main>
    );
  }
  return <SettingsForm room={room.data} />;
}

function SettingsForm({ room }: { room: RoomDetail }) {
  const navigate = useNavigate();
  const update = useUpdateSettings(room.id);
  const deleteRoom = useDeleteRoom(room.id);
  const canEdit = room.my_role !== "member";
  const [numbers, setNumbers] = useState(() =>
    Object.fromEntries(NUMBERS.map(({ key }) => [key, String(room.settings[key])])),
  );
  const [verify, setVerify] = useState(room.settings.require_verification);
  const [approval, setApproval] = useState(room.settings.join_approval);
  const [saved, setSaved] = useState(false);

  function submit(event: FormEvent) {
    event.preventDefault();
    const changes: Partial<RoomSettings> = {};
    for (const { key } of NUMBERS) {
      const value = Number(numbers[key]);
      if (value !== room.settings[key]) changes[key] = value;
    }
    if (verify !== room.settings.require_verification) changes.require_verification = verify;
    if (approval !== room.settings.join_approval) changes.join_approval = approval;
    if (Object.keys(changes).length === 0) {
      setSaved(true);
      return;
    }
    setSaved(false);
    update.mutate(changes, { onSuccess: () => setSaved(true) });
  }

  function remove() {
    if (window.confirm(`Delete ${room.name} and everything in it? This cannot be undone.`)) {
      deleteRoom.mutate(undefined, { onSuccess: () => navigate("/") });
    }
  }

  return (
    <main className="flex flex-1 flex-col gap-6 pb-8">
      <PageHeader title="Settings" back={`/rooms/${room.id}`} backLabel={room.name} />
      {!canEdit && <p className="text-sm text-stone-600">Only admins can change these.</p>}

      <form onSubmit={submit} className="space-y-4">
        {NUMBERS.map(({ key, label, min, max }) => (
          <Field
            key={key}
            label={label}
            name={key}
            type="number"
            inputMode="numeric"
            min={min}
            max={max}
            required
            disabled={!canEdit}
            value={numbers[key]}
            onChange={(event) => setNumbers({ ...numbers, [key]: event.target.value })}
          />
        ))}
        <label className="flex items-start gap-3 text-base">
          <input
            type="checkbox"
            className="mt-1.5"
            disabled={!canEdit}
            checked={verify}
            onChange={(event) => setVerify(event.target.checked)}
          />
          <span>Chores need to be verified</span>
        </label>
        <label className="flex items-start gap-3 text-base">
          <input
            type="checkbox"
            className="mt-1.5"
            disabled={!canEdit}
            checked={approval}
            onChange={(event) => setApproval(event.target.checked)}
          />
          <span>New joiners wait for admin approval</span>
        </label>
        <p className="text-xs text-stone-500">
          Changes apply to chores posted from now on. Only photos are deleted after the retention
          period; the record stays in the stats.
        </p>
        <ErrorText error={update.error} />
        {saved && (
          <p role="status" className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
            Saved
          </p>
        )}
        {canEdit && (
          <Button type="submit" block disabled={update.isPending}>
            Save settings
          </Button>
        )}
      </form>

      {room.my_role === "owner" && (
        <section aria-labelledby="danger" className="space-y-3 border-t border-stone-200 pt-6">
          <h2 id="danger" className="text-lg font-semibold">
            Delete room
          </h2>
          <p className="text-sm text-stone-600">
            Removes the room with its chores, members and invites for everyone.
          </p>
          <ErrorText error={deleteRoom.error} />
          <Button variant="danger" block disabled={deleteRoom.isPending} onClick={remove}>
            Delete room
          </Button>
        </section>
      )}
    </main>
  );
}
