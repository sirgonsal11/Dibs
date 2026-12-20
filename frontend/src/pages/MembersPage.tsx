import { useNavigate, useParams } from "react-router";

import { useMe } from "../api/auth";
import {
  useApproveMember,
  useChangeRole,
  useMembers,
  useRemoveMember,
  useRoom,
} from "../api/rooms";
import type { Member } from "../api/types";
import { Button, ErrorText, Loading, PageHeader } from "../components/ui";
import { canManage } from "../lib/roles";

const small = "!px-3 !py-2 !text-sm";

export function MembersPage() {
  const roomId = Number(useParams().roomId);
  const navigate = useNavigate();
  const { data: user } = useMe();
  const room = useRoom(roomId);
  const members = useMembers(roomId);
  const approve = useApproveMember(roomId);
  const changeRole = useChangeRole(roomId);
  const remove = useRemoveMember(roomId);

  if (room.isPending || members.isPending) return <Loading />;
  if (room.isError || members.isError) {
    return (
      <main className="py-6">
        <PageHeader title="Members" back={`/rooms/${roomId}`} backLabel="Room" />
        <ErrorText error={room.error ?? members.error} />
      </main>
    );
  }

  const list = members.data;
  const me = list.find((m) => m.user_id === user?.id);
  const isAdmin = room.data.my_role !== "member";
  const pending = list.filter((m) => m.status === "pending");
  const active = list.filter((m) => m.status === "active");
  const nameOf = (id: number | null) => list.find((m) => m.user_id === id)?.display_name;

  function ask(message: string, action: () => void) {
    if (window.confirm(message)) action();
  }

  function row(member: Member) {
    const isMe = member.user_id === user?.id;
    const manageable = me !== undefined && canManage(list, me, member);
    const promotedBy = nameOf(member.promoted_by);
    return (
      <li
        key={member.user_id}
        className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border border-stone-200 bg-white p-3"
      >
        <div className="min-w-0 flex-1">
          <p className="truncate font-semibold">
            {member.display_name}
            {isMe && <span className="font-normal text-stone-500"> (you)</span>}
          </p>
          <p className="text-sm capitalize text-stone-600">
            {member.role}
            {promotedBy && member.role === "admin" && (
              <span className="normal-case"> · promoted by {promotedBy}</span>
            )}
          </p>
        </div>
        <div className="flex gap-2">
          {member.status === "pending" && isAdmin && (
            <Button
              className={small}
              disabled={approve.isPending}
              aria-label={`Approve ${member.display_name}`}
              onClick={() => approve.mutate(member.user_id)}
            >
              Approve
            </Button>
          )}
          {member.status === "active" && isAdmin && member.role === "member" && (
            <Button
              variant="secondary"
              className={small}
              disabled={changeRole.isPending}
              aria-label={`Make ${member.display_name} an admin`}
              onClick={() => changeRole.mutate({ userId: member.user_id, role: "admin" })}
            >
              Make admin
            </Button>
          )}
          {member.status === "active" && member.role === "admin" && manageable && (
            <Button
              variant="secondary"
              className={small}
              disabled={changeRole.isPending}
              aria-label={`Remove admin rights from ${member.display_name}`}
              onClick={() => changeRole.mutate({ userId: member.user_id, role: "member" })}
            >
              Remove admin
            </Button>
          )}
          {manageable && (
            <Button
              variant="danger"
              className={small}
              disabled={remove.isPending}
              aria-label={`${member.status === "pending" ? "Decline" : "Remove"} ${member.display_name}`}
              onClick={() =>
                ask(
                  `${member.status === "pending" ? "Decline" : "Remove"} ${member.display_name}?`,
                  () => remove.mutate(member.user_id),
                )
              }
            >
              {member.status === "pending" ? "Decline" : "Remove"}
            </Button>
          )}
        </div>
      </li>
    );
  }

  return (
    <main className="flex flex-1 flex-col gap-6 pb-8">
      <PageHeader title="Members" back={`/rooms/${roomId}`} backLabel={room.data.name} />
      <ErrorText error={approve.error ?? changeRole.error ?? remove.error} />

      {pending.length > 0 && (
        <section aria-labelledby="waiting" className="space-y-2">
          <h2 id="waiting" className="text-lg font-semibold">
            Waiting to join
          </h2>
          <ul className="space-y-2">{pending.map(row)}</ul>
        </section>
      )}

      <section aria-labelledby="everyone" className="space-y-2">
        <h2 id="everyone" className="text-lg font-semibold">
          In this room ({active.length})
        </h2>
        <ul className="space-y-2">{active.map(row)}</ul>
      </section>

      {room.data.my_role !== "owner" && (
        <Button
          variant="danger"
          block
          disabled={remove.isPending}
          onClick={() =>
            user &&
            ask(`Leave ${room.data.name}?`, () =>
              remove.mutate(user.id, { onSuccess: () => navigate("/") }),
            )
          }
        >
          Leave room
        </Button>
      )}
    </main>
  );
}
