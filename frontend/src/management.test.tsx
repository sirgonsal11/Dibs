import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Member } from "./api/types";
import { subtreeIds, canManage } from "./lib/roles";
import { installFakeApi, member, ROOM } from "./test/fakeApi";
import { renderApp } from "./test/render";

afterEach(() => vi.unstubAllGlobals());

const asAdmin = { ...ROOM, my_role: "admin" as const };
const asMember = { ...ROOM, my_role: "member" as const };

describe("who can manage whom", () => {
  const owner = member(1, "Alex", "owner");
  const adminB: Member = { ...member(2, "Blake", "admin"), promoted_by: 1 };
  const adminC: Member = { ...member(3, "Casey", "admin"), promoted_by: 2 };
  const plain = member(4, "Drew");
  const all = [owner, adminB, adminC, plain];

  it("finds people below someone in the tree", () => {
    expect([...subtreeIds(all, 1)].sort()).toEqual([2, 3]);
    expect([...subtreeIds(all, 2)]).toEqual([3]);
  });

  it("lets the owner manage anyone but themselves", () => {
    expect(canManage(all, owner, adminC)).toBe(true);
    expect(canManage(all, owner, owner)).toBe(false);
  });

  it("keeps an admin to their own subtree, but lets them remove plain members", () => {
    expect(canManage(all, adminB, adminC)).toBe(true);
    expect(canManage(all, adminC, adminB)).toBe(false);
    expect(canManage(all, adminB, owner)).toBe(false);
    expect(canManage(all, adminC, plain)).toBe(true);
  });

  it("gives plain members no powers", () => {
    expect(canManage(all, plain, adminC)).toBe(false);
  });
});

describe("members screen", () => {
  it("lets the owner promote a member", async () => {
    const api = installFakeApi();
    renderApp("/rooms/7/members");
    await userEvent.click(await screen.findByRole("button", { name: "Make Blake an admin" }));
    await waitFor(() => expect(api.calls).toContain("PATCH /rooms/7/members/2"));
    expect(await screen.findByText(/promoted by Alex/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Remove admin rights from Blake" })).toBeInTheDocument();
  });

  it("approves someone waiting to join", async () => {
    const api = installFakeApi({
      members: [member(1, "Alex", "owner"), { ...member(2, "Blake"), status: "pending" }],
    });
    renderApp("/rooms/7/members");
    expect(await screen.findByText("Waiting to join")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Approve Blake" }));
    await waitFor(() => expect(api.calls).toContain("POST /rooms/7/members/2/approve"));
    await waitFor(() => expect(screen.queryByText("Waiting to join")).not.toBeInTheDocument());
  });

  it("removes a member after confirming", async () => {
    const api = installFakeApi();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    renderApp("/rooms/7/members");
    await userEvent.click(await screen.findByRole("button", { name: "Remove Casey" }));
    await waitFor(() => expect(api.calls).toContain("DELETE /rooms/7/members/3"));
    await waitFor(() => expect(screen.queryByText("Casey")).not.toBeInTheDocument());
  });

  it("does nothing when the confirmation is declined", async () => {
    const api = installFakeApi();
    vi.spyOn(window, "confirm").mockReturnValue(false);
    renderApp("/rooms/7/members");
    await userEvent.click(await screen.findByRole("button", { name: "Remove Casey" }));
    expect(api.calls).not.toContain("DELETE /rooms/7/members/3");
  });

  it("shows plain members no management buttons, and lets them leave", async () => {
    const api = installFakeApi({
      room: asMember,
      members: [member(1, "Alex"), member(2, "Blake"), member(3, "Casey")],
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const router = renderApp("/rooms/7/members");
    await screen.findByText("Blake");
    expect(screen.queryByRole("button", { name: /Make .* an admin/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Remove Blake/ })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Leave room" }));
    await waitFor(() => expect(api.calls).toContain("DELETE /rooms/7/members/1"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  });

  it("does not offer the owner a way to leave", async () => {
    installFakeApi();
    renderApp("/rooms/7/members");
    await screen.findByText("Blake");
    expect(screen.queryByRole("button", { name: "Leave room" })).not.toBeInTheDocument();
  });

  it("does not let an admin touch the admin above them", async () => {
    installFakeApi({
      room: asAdmin,
      me: { id: 2, email: "b@example.com", display_name: "Blake" },
      members: [
        member(1, "Alex", "owner"),
        { ...member(2, "Blake", "admin"), promoted_by: 1 },
        member(3, "Casey"),
      ],
    });
    renderApp("/rooms/7/members");
    await screen.findByText("Casey");
    expect(screen.getByRole("button", { name: "Remove Casey" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove Alex" })).not.toBeInTheDocument();
  });
});

describe("settings screen", () => {
  it("shows the current values and sends only what changed", async () => {
    const api = installFakeApi();
    renderApp("/rooms/7/settings");
    const due = await screen.findByLabelText(/Due window/);
    expect(due).toHaveValue(24);
    await userEvent.clear(due);
    await userEvent.type(due, "12");
    await userEvent.click(screen.getByLabelText("New joiners wait for admin approval"));
    await userEvent.click(screen.getByRole("button", { name: "Save settings" }));
    expect(await screen.findByText("Saved")).toBeInTheDocument();
    expect(api.state.room.settings).toMatchObject({
      due_hours: 12,
      join_approval: true,
      retention_days: 7,
    });
  });

  it("is read-only for plain members", async () => {
    installFakeApi({ room: asMember });
    renderApp("/rooms/7/settings");
    expect(await screen.findByLabelText(/Due window/)).toBeDisabled();
    expect(screen.getByText("Only admins can change these.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save settings" })).not.toBeInTheDocument();
  });

  it("offers room deletion to the owner only", async () => {
    installFakeApi({ room: asAdmin });
    renderApp("/rooms/7/settings");
    await screen.findByLabelText(/Due window/);
    expect(screen.queryByRole("button", { name: "Delete room" })).not.toBeInTheDocument();
  });

  it("deletes the room after confirming and goes home", async () => {
    const api = installFakeApi();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const router = renderApp("/rooms/7/settings");
    await userEvent.click(await screen.findByRole("button", { name: "Delete room" }));
    await waitFor(() => expect(api.calls).toContain("DELETE /rooms/7"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  });
});

describe("stats screen", () => {
  it("shows a record for each person", async () => {
    installFakeApi({
      stats: [
        {
          user_id: 1,
          display_name: "Alex",
          posted: 5,
          did_myself: 3,
          done_for_me: 1,
          did_for_others: 2,
          avg_resolve_seconds: 5400,
          overdue: 1,
        },
        {
          user_id: 2,
          display_name: "Blake",
          posted: 0,
          did_myself: 0,
          done_for_me: 0,
          did_for_others: 0,
          avg_resolve_seconds: null,
          overdue: 0,
        },
      ],
    });
    renderApp("/rooms/7/stats");
    const alex = within(await screen.findByRole("listitem", { name: "Alex" }));
    expect(alex.getByText("1h 30m")).toBeInTheDocument();
    expect(alex.getByText("Did for others").nextSibling).toHaveTextContent("2");
    const blake = within(screen.getByRole("listitem", { name: "Blake" }));
    expect(blake.getByText("–")).toBeInTheDocument();
  });
});

describe("inbox", () => {
  const note = (id: number, kind: string, read: boolean) => ({
    id,
    kind,
    task_id: 100,
    room_id: 7,
    category: "dishes" as const,
    created_at: new Date(Date.now() - 600_000).toISOString(),
    read_at: read ? "2026-12-20T09:00:00+00:00" : null,
  });

  it("shows the unread count on the home page", async () => {
    installFakeApi({ notifications: [note(1, "review_requested", false), note(2, "task_approved", true)] });
    renderApp("/");
    expect(await screen.findByLabelText("1 unread")).toBeInTheDocument();
  });

  it("lists notifications in plain words and marks one read when opened", async () => {
    const api = installFakeApi({
      notifications: [note(1, "review_requested", false), note(2, "task_approved", true)],
    });
    const router = renderApp("/notifications");
    expect(await screen.findByText("Dishes task is waiting for your review")).toBeInTheDocument();
    expect(screen.getByText("Your dishes task was approved")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("link", { name: /waiting for your review/ }));
    await waitFor(() => expect(api.calls).toContain("POST /notifications/1/read"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/tasks/100"));
  });

  it("marks everything read", async () => {
    const api = installFakeApi({
      notifications: [note(1, "review_requested", false), note(2, "task_rejected", false)],
    });
    renderApp("/notifications");
    await userEvent.click(await screen.findByRole("button", { name: "Mark all read" }));
    await waitFor(() => expect(api.calls).toContain("POST /notifications/read-all"));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Mark all read" })).not.toBeInTheDocument());
  });

  it("says when there is nothing", async () => {
    installFakeApi();
    renderApp("/notifications");
    expect(await screen.findByText("Nothing yet.")).toBeInTheDocument();
  });
});
