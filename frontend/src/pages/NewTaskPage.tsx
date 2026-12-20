import { type FormEvent, useState } from "react";
import { useNavigate, useParams } from "react-router";

import { useRoom } from "../api/rooms";
import { useCreateTask } from "../api/tasks";
import { CATEGORIES, type Category, type TaskType } from "../api/types";
import { Field } from "../components/Field";
import { PhotoPicker } from "../components/PhotoPicker";
import { Button, ErrorText, Loading, PageHeader } from "../components/ui";

export function NewTaskPage() {
  const roomId = Number(useParams().roomId);
  const room = useRoom(roomId);
  const create = useCreateTask(roomId);
  const navigate = useNavigate();

  const [type, setType] = useState<TaskType>("pending");
  const [photo, setPhoto] = useState<File | null>(null);
  const [category, setCategory] = useState<Category>("dishes");
  const [note, setNote] = useState("");
  const [dueHours, setDueHours] = useState("");

  if (room.isPending) return <Loading />;
  if (room.error) return <ErrorText error={room.error} />;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!photo) return;
    create.mutate(
      {
        photo,
        category,
        type,
        note: note.trim(),
        dueHours: type === "pending" && dueHours ? Number(dueHours) : undefined,
      },
      { onSuccess: (task) => navigate(`/tasks/${task.id}`, { replace: true }) },
    );
  }

  const isLog = type === "log";
  return (
    <main className="pb-10">
      <PageHeader title="Post a chore" back={`/rooms/${roomId}`} backLabel={room.data.name} />
      <form onSubmit={submit} className="space-y-4">
        <div role="group" aria-label="Kind of post" className="grid grid-cols-2 gap-2">
          {(
            [
              ["pending", "Needs doing"],
              ["log", "Already done"],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={type === value}
              onClick={() => setType(value)}
              className={`rounded-lg px-3 py-3 text-sm font-semibold ${
                type === value ? "bg-teal-700 text-white" : "bg-stone-200 text-stone-700"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <PhotoPicker
          label={isLog ? "Photo of what you did" : "Photo of the mess"}
          file={photo}
          onChange={setPhoto}
        />

        <div className="space-y-1">
          <label htmlFor="category" className="block text-sm font-medium text-stone-700">
            Category
          </label>
          <select
            id="category"
            value={category}
            onChange={(event) => setCategory(event.target.value as Category)}
            className="block w-full rounded-lg border border-stone-300 bg-white px-3 py-3 text-base"
          >
            {CATEGORIES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <Field
          label="Note (optional)"
          name="note"
          maxLength={500}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />

        {!isLog && (
          <Field
            label="Due in (hours)"
            name="due-hours"
            type="number"
            inputMode="numeric"
            min={1}
            max={72}
            placeholder={String(room.data.settings.due_hours)}
            hint={`Between 1 and 72. Leave empty for the room's ${room.data.settings.due_hours} hours.`}
            value={dueHours}
            onChange={(event) => setDueHours(event.target.value)}
          />
        )}

        <ErrorText error={create.error} />
        <Button type="submit" block disabled={create.isPending || !photo}>
          {create.isPending ? "Posting…" : "Post"}
        </Button>
      </form>
    </main>
  );
}
