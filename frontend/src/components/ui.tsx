import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router";

import type { Task } from "../api/types";
import { statusLabel } from "../lib/format";

const BUTTON = {
  primary: "bg-teal-700 text-white active:bg-teal-800",
  secondary: "border border-stone-300 bg-white text-stone-800 active:bg-stone-100",
  danger: "border border-red-300 bg-white text-red-700 active:bg-red-50",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: keyof typeof BUTTON;
  block?: boolean;
}

export function Button({ variant = "primary", block, className = "", ...props }: ButtonProps) {
  return (
    <button
      type="button"
      {...props}
      className={`rounded-lg px-4 py-3 text-base font-semibold disabled:opacity-60 ${BUTTON[variant]} ${block ? "w-full" : ""} ${className}`}
    />
  );
}

export function ErrorText({ error }: { error: Error | null }) {
  if (!error) return null;
  return (
    <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
      {error.message}
    </p>
  );
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return (
    <p role="status" className="py-12 text-center text-stone-500">
      {what}…
    </p>
  );
}

export function PageHeader({
  title,
  back,
  backLabel = "Back",
  action,
}: {
  title: string;
  back?: string;
  backLabel?: string;
  action?: ReactNode;
}) {
  return (
    <header className="pb-4 pt-4">
      {back && (
        <Link to={back} className="text-sm font-medium text-teal-700">
          ← {backLabel}
        </Link>
      )}
      <div className="mt-1 flex items-center justify-between gap-3">
        <h1 className="truncate text-2xl font-bold text-teal-800">{title}</h1>
        {action}
      </div>
    </header>
  );
}

const BADGE: Record<string, string> = {
  open: "bg-amber-100 text-amber-800",
  pending_review: "bg-sky-100 text-sky-800",
  done: "bg-emerald-100 text-emerald-800",
  cancelled: "bg-stone-200 text-stone-600",
  overdue: "bg-red-100 text-red-700",
};

export function StatusBadge({ task }: { task: Task }) {
  const style = task.overdue ? BADGE.overdue : BADGE[task.status];
  const text = task.overdue ? "Overdue" : statusLabel(task);
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${style}`}>{text}</span>
  );
}
