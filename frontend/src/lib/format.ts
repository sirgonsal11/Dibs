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

/** "3h 20m" for an average time, or a dash when there is nothing to average yet. */
export function duration(seconds: number | null): string {
  if (seconds === null) return "–";
  const minutes = Math.round(seconds / 60);
  if (minutes < 1) return "under 1m";
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return minutes % 60 ? `${hours}h ${minutes % 60}m` : `${hours}h`;
  const days = Math.floor(hours / 24);
  return hours % 24 ? `${days}d ${hours % 24}h` : `${days}d`;
}

const NOTIFICATION_TEXT: Record<string, (what: string) => string> = {
  review_requested: (what) => `${what} is waiting for your review`,
  task_completed: (what) => `Someone cleaned up your ${what.toLowerCase()}`,
  task_approved: (what) => `Your ${what.toLowerCase()} was approved`,
  task_rejected: (what) => `Your ${what.toLowerCase()} was sent back`,
  task_cancelled: (what) => `${what} was cancelled`,
  reminder_halfway: (what) => `Your ${what.toLowerCase()} is halfway to its due time`,
  task_overdue: (what) => `Your ${what.toLowerCase()} is overdue`,
  task_auto_approved: (what) => `${what} was approved automatically`,
};

export function notificationText(kind: string, what: string): string {
  return NOTIFICATION_TEXT[kind]?.(what) ?? "Something changed";
}
