import { Outlet } from "react-router";

/** A phone-sized column, centred on bigger screens. Pages fill it. */
export function Layout() {
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col px-4 pb-[env(safe-area-inset-bottom)] pt-[env(safe-area-inset-top)]">
      <Outlet />
    </div>
  );
}
