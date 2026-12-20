import { Navigate, Outlet } from "react-router";

import { useMe } from "../api/auth";

function Loading() {
  return (
    <p role="status" className="py-16 text-center text-stone-500">
      Loading…
    </p>
  );
}

/** Pages for logged-in people. Everyone else is sent to the login page. */
export function RequireAuth() {
  const { data: user, isPending } = useMe();
  if (isPending) return <Loading />;
  return user ? <Outlet /> : <Navigate to="/login" replace />;
}

/** Login and sign-up: someone already logged in has no need for them. */
export function GuestOnly() {
  const { data: user, isPending } = useMe();
  if (isPending) return <Loading />;
  return user ? <Navigate to="/" replace /> : <Outlet />;
}
