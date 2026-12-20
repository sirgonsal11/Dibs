import { Navigate, Outlet, useLocation } from "react-router";

import { useMe } from "../api/auth";
import { loginPath, useNext } from "../lib/next";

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
  const location = useLocation();
  if (isPending) return <Loading />;
  // Remember where they were going, so an invite link survives the login.
  const here = location.pathname + location.search;
  return user ? <Outlet /> : <Navigate to={loginPath(here)} replace />;
}

/** Login and sign-up: someone already logged in has no need for them. */
export function GuestOnly() {
  const { data: user, isPending } = useMe();
  const next = useNext();
  if (isPending) return <Loading />;
  return user ? <Navigate to={next} replace /> : <Outlet />;
}
