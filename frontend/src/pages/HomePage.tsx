import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router";

import { useLogout, useMe } from "../api/auth";
import { useUnreadCount } from "../api/notifications";
import { useCreateRoom, useJoin, useRooms } from "../api/rooms";
import { Field } from "../components/Field";
import { Button, ErrorText, Loading } from "../components/ui";

export function HomePage() {
  const { data: user } = useMe();
  const rooms = useRooms();
  const unread = useUnreadCount();
  const logout = useLogout();
  const navigate = useNavigate();

  return (
    <main className="flex flex-1 flex-col gap-8 py-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-teal-800">Dibs</h1>
          <p className="text-sm text-stone-600">Hi, {user?.display_name}</p>
        </div>
        <div className="flex items-center gap-2">
        <Link
          to="/notifications"
          className="relative rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm font-semibold text-stone-800 active:bg-stone-100"
        >
          Inbox
          {unread.data ? (
            <span
              aria-label={`${unread.data} unread`}
              className="ml-1.5 rounded-full bg-teal-700 px-1.5 py-0.5 text-xs text-white"
            >
              {unread.data}
            </span>
          ) : null}
        </Link>
        <Button
          variant="secondary"
          className="!px-3 !py-2 !text-sm"
          disabled={logout.isPending}
          onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/login") })}
        >
          Log out
        </Button>
        </div>
      </header>

      <section aria-labelledby="rooms-heading" className="space-y-3">
        <h2 id="rooms-heading" className="text-lg font-semibold">
          Your rooms
        </h2>
        {rooms.isPending && <Loading />}
        <ErrorText error={rooms.error} />
        {rooms.data?.length === 0 && (
          <p className="text-stone-600">You are not in a room yet. Create one or join with a code.</p>
        )}
        <ul className="space-y-2">
          {rooms.data?.map((room) => (
            <li key={room.id}>
              {room.status === "pending" ? (
                <div className="rounded-xl border border-dashed border-stone-300 bg-white p-4">
                  <p className="font-semibold">{room.name}</p>
                  <p className="text-sm text-stone-600">Waiting for an admin to let you in</p>
                </div>
              ) : (
                <Link
                  to={`/rooms/${room.id}`}
                  className="block rounded-xl border border-stone-200 bg-white p-4 shadow-sm active:bg-stone-50"
                >
                  <p className="font-semibold">{room.name}</p>
                  <p className="text-sm capitalize text-stone-600">{room.role}</p>
                </Link>
              )}
            </li>
          ))}
        </ul>
      </section>

      <CreateRoom />
      <JoinWithCode />
    </main>
  );
}

function CreateRoom() {
  const create = useCreateRoom();
  const navigate = useNavigate();
  const [name, setName] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    create.mutate(name.trim(), { onSuccess: (room) => navigate(`/rooms/${room.id}`) });
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <h2 className="text-lg font-semibold">Start a room</h2>
      <Field
        label="Room name"
        name="room-name"
        required
        maxLength={100}
        placeholder="Flat 4B"
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <ErrorText error={create.error} />
      <Button type="submit" block disabled={create.isPending}>
        Create room
      </Button>
    </form>
  );
}

function JoinWithCode() {
  const join = useJoin();
  const navigate = useNavigate();
  const [code, setCode] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    join.mutate(
      { code: code.trim().toUpperCase() },
      {
        onSuccess: (membership) =>
          navigate(membership.status === "active" ? `/rooms/${membership.room_id}` : "/"),
      },
    );
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <h2 className="text-lg font-semibold">Join with a code</h2>
      <Field
        label="Invite code"
        name="code"
        required
        maxLength={6}
        autoCapitalize="characters"
        autoComplete="off"
        placeholder="ABC234"
        value={code}
        onChange={(event) => setCode(event.target.value)}
      />
      <ErrorText error={join.error} />
      {join.isSuccess && join.data.status === "pending" && (
        <p role="status" className="rounded-lg bg-sky-50 px-3 py-2 text-sm text-sky-800">
          Request sent. An admin needs to let you in.
        </p>
      )}
      <Button type="submit" variant="secondary" block disabled={join.isPending}>
        Join room
      </Button>
    </form>
  );
}
