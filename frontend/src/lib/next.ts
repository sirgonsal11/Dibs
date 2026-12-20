import { useSearchParams } from "react-router";

/** Where to go after logging in. Only paths inside this app are honoured. */
export function useNext(): string {
  const [params] = useSearchParams();
  const next = params.get("next");
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
}

/** The login link that returns here afterwards. */
export function loginPath(next: string): string {
  return next === "/" ? "/login" : `/login?next=${encodeURIComponent(next)}`;
}

export function registerPath(next: string): string {
  return next === "/" ? "/register" : `/register?next=${encodeURIComponent(next)}`;
}
