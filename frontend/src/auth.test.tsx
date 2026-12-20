import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { RouterProvider } from "react-router/dom";
import { createMemoryRouter } from "react-router";

import { routes } from "./routes";

const alex = { id: 1, email: "alex@example.com", display_name: "Alex" };

/** A tiny fake backend: who is logged in, and who is registered. */
function fakeBackend(options: { loggedIn?: boolean; takenEmail?: string } = {}) {
  let user: typeof alex | null = options.loggedIn ? alex : null;
  const calls: string[] = [];
  const json = (status: number, body?: unknown) =>
    new Response(body === undefined ? null : JSON.stringify(body), { status });

  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const route = `${init?.method ?? "GET"} ${url.replace("/api", "")}`;
      calls.push(route);
      const body = init?.body ? JSON.parse(String(init.body)) : {};

      switch (route) {
        case "GET /rooms":
          return json(200, []);
        case "GET /me":
          return user ? json(200, user) : json(401, { detail: "Not logged in" });
        case "POST /auth/login":
          if (body.password !== "correct-horse") {
            return json(401, { detail: "Wrong email or password" });
          }
          user = alex;
          return json(200, alex);
        case "POST /auth/register":
          if (body.email === options.takenEmail) {
            return json(409, { detail: "That email is already registered" });
          }
          return json(201, { ...alex, email: body.email, display_name: body.display_name });
        case "POST /auth/logout":
          user = null;
          return json(204);
        default:
          return json(404, { detail: "Not found" });
      }
    }),
  );
  return calls;
}

function renderApp(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

afterEach(() => vi.unstubAllGlobals());

describe("logging in", () => {
  it("sends a logged-out visitor to the login page", async () => {
    fakeBackend();
    const router = renderApp("/");
    expect(await screen.findByRole("heading", { name: "Dibs" })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/login");
  });

  it("logs in and lands on the home page", async () => {
    fakeBackend();
    renderApp("/login");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Email"), "alex@example.com");
    await user.type(screen.getByLabelText("Password"), "correct-horse");
    await user.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByText("Hi, Alex")).toBeInTheDocument();
  });

  it("shows the backend's message for a wrong password and stays put", async () => {
    fakeBackend();
    const router = renderApp("/login");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Email"), "alex@example.com");
    await user.type(screen.getByLabelText("Password"), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Wrong email or password");
    expect(router.state.location.pathname).toBe("/login");
  });

  it("skips the login page for someone already logged in", async () => {
    fakeBackend({ loggedIn: true });
    const router = renderApp("/login");
    expect(await screen.findByText("Hi, Alex")).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/");
  });
});

describe("registering", () => {
  it("creates the account, logs in and lands on the home page", async () => {
    const calls = fakeBackend();
    renderApp("/register");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Your name"), "Alex");
    await user.type(screen.getByLabelText("Email"), "alex@example.com");
    await user.type(screen.getByLabelText("Password"), "correct-horse");
    await user.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByText("Your rooms")).toBeInTheDocument();
    expect(calls).toContain("POST /auth/register");
    expect(calls).toContain("POST /auth/login");
  });

  it("says when the email is already taken", async () => {
    fakeBackend({ takenEmail: "alex@example.com" });
    renderApp("/register");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Your name"), "Alex");
    await user.type(screen.getByLabelText("Email"), "alex@example.com");
    await user.type(screen.getByLabelText("Password"), "correct-horse");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("already registered");
  });

  it("links between the two forms", async () => {
    fakeBackend();
    const router = renderApp("/login");
    await userEvent.click(await screen.findByRole("link", { name: "Create an account" }));
    expect(await screen.findByLabelText("Your name")).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/register");
  });
});

describe("logging out", () => {
  it("returns to the login page", async () => {
    fakeBackend({ loggedIn: true });
    const router = renderApp("/");
    await userEvent.click(await screen.findByRole("button", { name: "Log out" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/login"));
    expect(await screen.findByLabelText("Email")).toBeInTheDocument();
  });
});

describe("unknown pages", () => {
  it("shows a not-found page", async () => {
    fakeBackend();
    renderApp("/nowhere");
    expect(await screen.findByText("Page not found")).toBeInTheDocument();
  });
});
