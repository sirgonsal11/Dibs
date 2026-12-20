import { useParams, useNavigate, Link } from "react-router";

import { useJoin } from "../api/rooms";
import { Button, ErrorText } from "../components/ui";

/** Where an invite link or QR code lands: /join/:token. */
export function JoinPage() {
  const { token = "" } = useParams();
  const join = useJoin();
  const navigate = useNavigate();

  // Joining is a deliberate tap, so a link preview or a stray visit never joins anyone.
  if (join.data?.status === "pending") {
    return (
      <main className="flex flex-1 flex-col justify-center gap-4 py-10">
        <h1 className="text-2xl font-bold text-teal-800">Request sent</h1>
        <p className="text-stone-700">An admin needs to let you in. It will show up under your rooms.</p>
        <Link to="/" className="font-medium text-teal-700 underline">
          Back to your rooms
        </Link>
      </main>
    );
  }

  return (
    <main className="flex flex-1 flex-col justify-center gap-4 py-10">
      <h1 className="text-2xl font-bold text-teal-800">You have been invited</h1>
      <p className="text-stone-700">Join the room to see its chores and post your own.</p>
      <ErrorText error={join.error} />
      <Button
        block
        disabled={join.isPending}
        onClick={() =>
          join.mutate(
            { token },
            {
              onSuccess: (membership) => {
                if (membership.status === "active") navigate(`/rooms/${membership.room_id}`);
              },
            },
          )
        }
      >
        {join.isPending ? "Joining…" : "Join room"}
      </Button>
      <Link to="/" className="text-center text-sm text-stone-600 underline">
        Not now
      </Link>
    </main>
  );
}
