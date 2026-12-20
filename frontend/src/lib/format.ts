import type { Task, TaskStatus } from "../api/types";

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/** "5m", "3h" or "2d": the biggest unit that fits. */
export function span(ms: number): string {
  const amount = Math.abs(ms);
  if (amount < HOUR) return `${Math.max(1, Math.round(amount / MINUTE))}m`;
  if (amount < 2 * DAY) return `${Math.round(amount / HOUR)}h`;
  return `${Math.round(amount / DAY)}d`;
}

export function timeAgo(iso: string, now = Date.now()): string {
  const ms = now - new Date(iso).getTime();
  return ms < MINUTE ? "just now" : `${span(ms)} ago`;
}

/** What to say about when an open task is due, or null if that does not apply. */
export function dueText(task: Task, now = Date.now()): string | null {
  if (task.status !== "open" || !task.due_at) return null;
  const left = new Date(task.due_at).getTime() - now;
  return left < 0 ? `Overdue by ${span(left)}` : `Due in ${span(left)}`;
}

export const STATUS_LABEL: Record<TaskStatus, string> = {
  open: "Open",
  pending_review: "Waiting for review",
  done: "Done",
  cancelled: "Cancelled",
};

export function statusLabel(task: Task): string {
  return task.type === "log" && task.status === "done" ? "Logged" : STATUS_LABEL[task.status];
}

/** Mirrors the backend rule: the poster has 10 minutes to cancel. */
export const CANCEL_WINDOW_MS = 10 * MINUTE;
