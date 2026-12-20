import { Link } from "react-router";

import { photoUrl } from "../api/tasks";
import { CATEGORIES, type Task } from "../api/types";
import { dueText, timeAgo } from "../lib/format";
import { StatusBadge } from "./ui";

export function categoryLabel(task: Task): string {
  return CATEGORIES.find((c) => c.value === task.category)?.label ?? task.category;
}

export function TaskCard({ task, owner }: { task: Task; owner: string }) {
  const due = dueText(task);
  return (
    <li>
      <Link
        to={`/tasks/${task.id}`}
        className="flex gap-3 rounded-xl border border-stone-200 bg-white p-3 shadow-sm active:bg-stone-50"
      >
        {task.has_before_photo ? (
          <img
            src={photoUrl(task.id, "before")}
            alt=""
            loading="lazy"
            className="h-20 w-20 flex-none rounded-lg bg-stone-200 object-cover"
          />
        ) : (
          <div className="h-20 w-20 flex-none rounded-lg bg-stone-200" />
        )}
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <p className="font-semibold">{categoryLabel(task)}</p>
            <StatusBadge task={task} />
          </div>
          <p className="text-sm text-stone-600">
            {owner} · {timeAgo(task.created_at)}
          </p>
          {task.note && <p className="truncate text-sm text-stone-700">{task.note}</p>}
          {due && <p className={`text-xs ${task.overdue ? "text-red-700" : "text-stone-500"}`}>{due}</p>}
        </div>
      </Link>
    </li>
  );
}
