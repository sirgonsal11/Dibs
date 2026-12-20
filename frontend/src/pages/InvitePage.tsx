import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { useParams } from "react-router";

import { useCreateInvite, useInvites, useRevokeInvite, useRoom } from "../api/rooms";
import { Button, ErrorText, Loading, PageHeader } from "../components/ui";

export function InvitePage() {
  const roomId = Number(useParams().roomId);
  const room = useRoom(roomId);
  const isAdmin = room.data !== undefined && room.data.my_role !== "member";
  const invites = useInvites(roomId, isAdmin);
  const create = useCreateInvite(roomId);
  const revoke = useRevokeInvite(roomId);
  const [copied, setCopied] = useState(false);

  const invite = invites.data?.find((i) => i.active);

  // The first visit makes an invite; after that the existing one is shown.
  useEffect(() => {
    if (invites.isSuccess && !invite && !create.isPending && !create.isError) create.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [invites.isSuccess, invite]);

  if (room.isPending) return <Loading />;
  if (room.error) return <ErrorText error={room.error} />;
  if (!isAdmin) {
    return (
      <main className="py-6">
        <PageHeader title="Invite" back={`/rooms/${roomId}`} backLabel={room.data.name} />
        <p className="text-stone-700">Only admins can invite people to this room.</p>
      </main>
    );
  }

  const link = invite ? `${window.location.origin}/join/${invite.token}` : "";

  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // No clipboard access (plain http on a phone, say): the link is on screen to copy by hand.
    }
  }

  return (
    <main className="flex flex-1 flex-col gap-5 pb-8">
      <PageHeader title="Invite people" back={`/rooms/${roomId}`} backLabel={room.data.name} />
      <ErrorText error={invites.error ?? create.error ?? revoke.error} />
      {!invite && <Loading what="Making an invite" />}
      {invite && (
        <>
          <div className="mx-auto rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            <QRCodeSVG value={link} size={208} role="img" aria-label="QR code for the invite link" />
          </div>
          <p className="text-center text-sm text-stone-600">
            Scan this with a phone camera, or share the link or code.
          </p>

          <div className="text-center">
            <p className="text-sm text-stone-600">Code</p>
            <p className="font-mono text-3xl font-bold tracking-widest">{invite.code}</p>
          </div>

          <p className="break-all rounded-lg bg-stone-100 px-3 py-2 text-xs text-stone-700">{link}</p>
          <Button block onClick={copy}>
            {copied ? "Copied" : "Copy link"}
          </Button>
          <p className="text-center text-xs text-stone-500">
            Expires {new Date(invite.expires_at).toLocaleDateString()} · used {invite.uses}
            {invite.max_uses ? ` of ${invite.max_uses}` : ""} times
          </p>
          <Button
            variant="danger"
            block
            disabled={revoke.isPending || create.isPending}
            onClick={() => revoke.mutate(invite.id)}
          >
            Replace with a new invite
          </Button>
        </>
      )}
    </main>
  );
}
