import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { installFakeApi } from "./test/fakeApi";
import { renderApp } from "./test/render";

afterEach(() => vi.unstubAllGlobals());

describe("your rooms", () => {
  it("lists rooms and opens one", async () => {
    installFakeApi();
    const router = renderApp("/");
    await userEvent.click(await screen.findByRole("link", { name: /Flat 4B/ }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/rooms/7"));
  });

  it("shows a room still waiting for approval without a link", async () => {
    installFakeApi({ rooms: [{ id: 9, name: "Their flat", role: "member", status: "pending" }] });
    renderApp("/");
    expect(await screen.findByText("Waiting for an admin to let you in")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Their flat/ })).not.toBeInTheDocument();
  });

  it("creates a room and goes into it", async () => {
    const api = installFakeApi({ rooms: [] });
    const router = renderApp("/");
    expect(await screen.findByText(/not in a room yet/)).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Room name"), "New flat");
    await userEvent.click(screen.getByRole("button", { name: "Create room" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/rooms/8"));
    expect(api.calls).toContain("POST /rooms");
  });

  it("joins with a typed code, upper-cased", async () => {
    const api = installFakeApi();
    const router = renderApp("/");
    await userEvent.type(await screen.findByLabelText("Invite code"), "abc234");
    await userEvent.click(screen.getByRole("button", { name: "Join room" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/rooms/7"));
    expect(api.calls).toContain("POST /join");
  });

  it("says when a code does not work", async () => {
    installFakeApi();
    renderApp("/");
    await userEvent.type(await screen.findByLabelText("Invite code"), "zzzzzz");
    await userEvent.click(screen.getByRole("button", { name: "Join room" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("This invite has expired");
  });

  it("explains a request that needs approval", async () => {
    installFakeApi({ joinStatus: "pending" });
    renderApp("/");
    await userEvent.type(await screen.findByLabelText("Invite code"), "abc234");
    await userEvent.click(screen.getByRole("button", { name: "Join room" }));
    expect(await screen.findByText(/Request sent/)).toBeInTheDocument();
  });
});

describe("the invite link", () => {
  it("asks a logged-out visitor to log in, then comes back to the invite", async () => {
    installFakeApi({ me: null });
    const router = renderApp("/join/abc123");
    await screen.findByLabelText("Email");
    expect(router.state.location.pathname).toBe("/login");
    expect(router.state.location.search).toBe("?next=%2Fjoin%2Fabc123");
    // The register link keeps the destination too.
    expect(screen.getByRole("link", { name: "Create an account" })).toHaveAttribute(
      "href",
      "/register?next=%2Fjoin%2Fabc123",
    );
  });

  it("does not join until the person taps the button", async () => {
    const api = installFakeApi();
    const router = renderApp("/join/abc123");
    expect(await screen.findByText("You have been invited")).toBeInTheDocument();
    expect(api.calls).not.toContain("POST /join");
    await userEvent.click(screen.getByRole("button", { name: "Join room" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/rooms/7"));
  });

  it("shows why a bad link fails", async () => {
    installFakeApi();
    renderApp("/join/bad");
    await userEvent.click(await screen.findByRole("button", { name: "Join room" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("expired");
  });

  it.each(["https://evil.example", "//evil.example", "javascript:alert(1)"])(
    "only follows next paths inside the app (%s)",
    async (next) => {
      installFakeApi(); // already logged in, so the login page forwards straight on
      const router = renderApp(`/login?next=${encodeURIComponent(next)}`);
      await screen.findByText("Hi, Alex");
      expect(router.state.location.pathname).toBe("/");
    },
  );
});

describe("sharing an invite", () => {
  it("makes an invite and shows the code, link and QR code", async () => {
    const api = installFakeApi();
    renderApp("/rooms/7/invite");
    expect(await screen.findByText("ABC234")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "QR code for the invite link" })).toBeInTheDocument();
    expect(screen.getByText(`${window.location.origin}/join/tok0`)).toBeInTheDocument();
    expect(api.calls.filter((c) => c === "POST /rooms/7/invites")).toHaveLength(1);
  });

  it("reuses an existing invite", async () => {
    const api = installFakeApi({
      invites: [
        {
          id: 40,
          room_id: 7,
          token: "existing",
          code: "QWERTY",
          expires_at: "2026-12-31T00:00:00+00:00",
          max_uses: null,
          uses: 2,
          revoked: false,
          active: true,
        },
      ],
    });
    renderApp("/rooms/7/invite");
    expect(await screen.findByText("QWERTY")).toBeInTheDocument();
    expect(api.calls).not.toContain("POST /rooms/7/invites");
  });

  it("replaces the invite", async () => {
    const api = installFakeApi();
    renderApp("/rooms/7/invite");
    await screen.findByText("ABC234");
    await userEvent.click(screen.getByRole("button", { name: "Replace with a new invite" }));
    await waitFor(() => expect(api.calls).toContain("DELETE /invites/50"));
    await waitFor(() =>
      expect(screen.getByText(`${window.location.origin}/join/tok1`)).toBeInTheDocument(),
    );
  });

  it("is for admins only", async () => {
    installFakeApi({ room: { ...(await import("./test/fakeApi")).ROOM, my_role: "member" } });
    renderApp("/rooms/7/invite");
    expect(await screen.findByText(/Only admins can invite/)).toBeInTheDocument();
  });
});
