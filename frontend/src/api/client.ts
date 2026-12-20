/** Talks to the backend through the dev server's /api proxy. */

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

type Detail = string | { msg?: string; loc?: unknown[] }[] | undefined;

/** The backend sends `detail` as text, or as a list for invalid input. */
export function messageFor(status: number, detail: Detail): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0].msg;
    if (first) return first.replace(/^Value error, /, "");
  }
  if (status === 401) return "Please log in";
  if (status >= 500) return "Something went wrong on our side. Try again.";
  return "That did not work";
}

export async function request<T>(
  path: string,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  let response: Response;
  try {
    // A FormData body (photo uploads) sets its own Content-Type with the boundary.
    const isForm = options.body instanceof FormData;
    response = await fetch(`/api${path}`, {
      method: options.method ?? "GET",
      headers: options.body === undefined || isForm ? undefined : { "Content-Type": "application/json" },
      body:
        options.body === undefined
          ? undefined
          : isForm
            ? (options.body as FormData)
            : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError(0, "Could not reach the server. Check your connection.");
  }

  if (response.status === 204) return undefined as T;

  const data = await response.json().catch(() => undefined);
  if (!response.ok) {
    throw new ApiError(response.status, messageFor(response.status, data?.detail));
  }
  return data as T;
}
