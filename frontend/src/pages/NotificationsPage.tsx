import { Link } from "react-router";

import { useMarkAllRead, useMarkRead, useNotifications } from "../api/notifications";
import { CATEGORIES, type AppNotification } from "../api/types";
import { Button, ErrorText, Loading, PageHeader } from "../components/ui";
import { notificationText, timeAgo } from "../lib/format";

function describe(item: AppNotification): string {
  const label = CATEGORIES.find((c) => c.value === item.category)?.label;
  return notificationText(item.kind, label ? `${label} task` : "Task");
}

export function NotificationsPage() {
  const inbox = useNotifications();
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();
  const anyUnread = inbox.data?.some((n) => n.read_at === null) ?? false;

  return (
    <main className="flex flex-1 flex-col gap-4 pb-8">
      <PageHeader
        title="Inbox"
        back="/"
        backLabel="Home"
        action={
          anyUnread && (
            <Button
              variant="secondary"
              className="!px-3 !py-2 !text-sm"
              disabled={markAll.isPending}
              onClick={() => markAll.mutate()}
            >
              Mark all read
            </Button>
          )
        }
      />
      {inbox.isPending && <Loading />}
      <ErrorText error={inbox.error ?? markRead.error ?? markAll.error} />
      {inbox.data?.length === 0 && <p className="py-8 text-center text-stone-600">Nothing yet.</p>}
      <ul className="space-y-2">
        {inbox.data?.map((item) => {
          const unread = item.read_at === null;
          const text = describe(item);
          const body = (
            <>
              <span className="flex items-start gap-2">
                {unread && (
                  <span
                    aria-label="Unread"
                    className="mt-1.5 h-2.5 w-2.5 flex-none rounded-full bg-teal-600"
                  />
                )}
                <span className={unread ? "font-semibold" : "text-stone-700"}>{text}</span>
              </span>
              <span className="block pl-0.5 text-xs text-stone-500">{timeAgo(item.created_at)}</span>
            </>
          );
          const style = `block rounded-xl border p-3 ${unread ? "border-teal-200 bg-teal-50" : "border-stone-200 bg-white"}`;
          return (
            <li key={item.id}>
              {item.task_id !== null ? (
                <Link
                  to={`/tasks/${item.task_id}`}
                  className={style}
                  onClick={() => unread && markRead.mutate(item.id)}
                >
                  {body}
                </Link>
              ) : (
                <button
                  type="button"
                  className={`${style} w-full text-left`}
                  onClick={() => unread && markRead.mutate(item.id)}
                >
                  {body}
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </main>
  );
}
