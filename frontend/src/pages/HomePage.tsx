import { useNavigate } from "react-router";

import { useLogout, useMe } from "../api/auth";

/** A placeholder until the rooms screens arrive in step 13. */
export function HomePage() {
  const { data: user } = useMe();
  const logout = useLogout();
  const navigate = useNavigate();

  return (
    <main className="flex flex-1 flex-col py-6">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-teal-800">Dibs</h1>
        <button
          type="button"
          disabled={logout.isPending}
          onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/login") })}
          className="rounded-lg border border-stone-300 px-3 py-2 text-sm font-medium text-stone-700 active:bg-stone-100"
        >
          Log out
        </button>
      </header>
      <p className="mt-8 text-lg">
        Hi, <span className="font-semibold">{user?.display_name}</span>.
      </p>
      <p className="mt-2 text-stone-600">Your rooms will show up here.</p>
    </main>
  );
}
