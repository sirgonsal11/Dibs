import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { ROOM, installFakeApi, task } from "./test/fakeApi";
import { photoFile, renderApp } from "./test/render";

afterEach(() => vi.unstubAllGlobals());

const ALEX = { id: 1, email: "alex@example.com", display_name: "Alex" };
const BLAKE = { id: 2, email: "blake@example.com", display_name: "Blake" };
const CASEY = { id: 3, email: "casey@example.com", display_name: "Casey" };
const asMember = { ...ROOM, my_role: "member" as const };

describe("the feed", () => {
  it("shows each task with its owner, status and due time", async () => {
    installFakeApi({
      tasks: [
        task({ id: 1, responsible_id: 2, note: "Pans", status: "open" }),
        task({ id: 2, responsible_id: 3, status: "open", overdue: true, due_at: new Date(Date.now() - 2 * 3_600_000).toISOString() }),
        task({ id: 3, responsible_id: 1, status: "pending_review" }),
        task({ id: 4, responsible_id: 1, type: "log", status: "done", category: "trash" }),
      ],
    });
    renderApp("/rooms/7");
    const items = await screen.findAllByRole("listitem");
    expect(items).toHaveLength(4);
    expect(within(items[0]).getByText("Blake", { exact: false })).toBeInTheDocument();
    expect(within(items[0]).getByText("Pans")).toBeInTheDocument();
    expect(within(items[1]).getByText("Overdue")).toBeInTheDocument();
    expect(within(items[1]).getByText(/Overdue by 2h/)).toBeInTheDocument();
    expect(within(items[2]).getByText("Waiting for review")).toBeInTheDocument();
    expect(within(items[3]).getByText("Logged")).toBeInTheDocument();
  });

  it("opens a task when tapped", async () => {
    installFakeApi({ tasks: [task({ id: 5 })] });
    const router = renderApp("/rooms/7");
    await userEvent.click(await screen.findByRole("link", { name: /Dishes/ }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/tasks/5"));
  });

  it("filters by status and by 'mine'", async () => {
    const api = installFakeApi({ tasks: [task()] });
    renderApp("/rooms/7");
    await screen.findByRole("link", { name: /Dishes/ });
    await userEvent.click(screen.getByRole("button", { name: "To review" }));
    await waitFor(() => expect(api.calls.some((c) => c.includes("status=pending_review"))).toBe(true));
    await userEvent.click(screen.getByLabelText("Mine"));
    await waitFor(() => expect(api.calls.some((c) => c.includes("mine=true"))).toBe(true));
  });

  it("explains an empty feed", async () => {
    installFakeApi();
    renderApp("/rooms/7");
    expect(await screen.findByText(/Nothing here yet/)).toBeInTheDocument();
  });

  it("offers invites to admins only", async () => {
    installFakeApi();
    renderApp("/rooms/7");
    expect(await screen.findByRole("link", { name: "Invite" })).toBeInTheDocument();
  });

  it("hides the invite link from plain members", async () => {
    installFakeApi({ room: asMember });
    renderApp("/rooms/7");
    await screen.findByText(/Nothing here yet/);
    expect(screen.queryByRole("link", { name: "Invite" })).not.toBeInTheDocument();
  });
});

describe("posting a chore", () => {
  it("opens the camera on phones through the file input", async () => {
    installFakeApi();
    renderApp("/rooms/7/new");
    const input = await screen.findByLabelText("Photo of the mess");
    expect(input).toHaveAttribute("type", "file");
    expect(input).toHaveAttribute("accept", "image/*");
    expect(input).toHaveAttribute("capture", "environment");
  });

  it("cannot be posted without a photo", async () => {
    installFakeApi();
    renderApp("/rooms/7/new");
    expect(await screen.findByRole("button", { name: "Post" })).toBeDisabled();
  });

  it("uploads the photo with its details and opens the new task", async () => {
    const api = installFakeApi();
    const router = renderApp("/rooms/7/new");
    await userEvent.upload(await screen.findByLabelText("Photo of the mess"), photoFile());
    await userEvent.selectOptions(screen.getByLabelText("Category"), "laundry");
    await userEvent.type(screen.getByLabelText("Note (optional)"), "Towels");
    await userEvent.type(screen.getByLabelText("Due in (hours)"), "6");
    await userEvent.click(screen.getByRole("button", { name: "Post" }));

    await waitFor(() => expect(router.state.location.pathname).toBe("/tasks/200"));
    const form = api.forms["POST /rooms/7/tasks"];
    expect((form.get("photo") as File).name).toBe("photo.jpg");
    expect(form.get("category")).toBe("laundry");
    expect(form.get("type")).toBe("pending");
    expect(form.get("note")).toBe("Towels");
    expect(form.get("due_hours")).toBe("6");
  });

  it("leaves the due time out to use the room's default", async () => {
    const api = installFakeApi();
    renderApp("/rooms/7/new");
    await userEvent.upload(await screen.findByLabelText("Photo of the mess"), photoFile());
    await userEvent.click(screen.getByRole("button", { name: "Post" }));
    await waitFor(() => expect(api.forms["POST /rooms/7/tasks"]).toBeDefined());
    expect(api.forms["POST /rooms/7/tasks"].has("due_hours")).toBe(false);
  });

  it("posts something already done as a log entry, with no due time", async () => {
    const api = installFakeApi();
    renderApp("/rooms/7/new");
    await userEvent.click(await screen.findByRole("button", { name: "Already done" }));
    expect(screen.queryByLabelText("Due in (hours)")).not.toBeInTheDocument();
    await userEvent.upload(screen.getByLabelText("Photo of what you did"), photoFile());
    await userEvent.click(screen.getByRole("button", { name: "Post" }));
    await waitFor(() => expect(api.forms["POST /rooms/7/tasks"]).toBeDefined());
    expect(api.forms["POST /rooms/7/tasks"].get("type")).toBe("log");
  });
});

describe("a task, as its owner", () => {
  it("must pick a verifier, and sends the after photo", async () => {
    const api = installFakeApi({ tasks: [task({ id: 5 })] });
    renderApp("/tasks/5");
    await userEvent.upload(await screen.findByLabelText("Photo of the result"), photoFile("after.jpg"));
    const picker = screen.getByLabelText("Who should check it?");
    // The owner cannot verify their own task.
    expect(within(picker).queryByRole("option", { name: "Alex" })).not.toBeInTheDocument();
    await userEvent.selectOptions(picker, "Blake");
    await userEvent.click(screen.getByRole("button", { name: "Mark as done" }));

    expect(await screen.findByText(/Blake needs to check it/)).toBeInTheDocument();
    const form = api.forms["POST /tasks/5/complete"];
    expect(form.get("verifier_id")).toBe("2");
    expect((form.get("photo") as File).name).toBe("after.jpg");
  });

  it("needs no verifier when the room does not require one", async () => {
    installFakeApi({
      tasks: [task({ id: 5 })],
      room: { ...ROOM, settings: { ...ROOM.settings, require_verification: false } },
    });
    renderApp("/tasks/5");
    await screen.findByLabelText("Photo of the result");
    expect(screen.queryByLabelText("Who should check it?")).not.toBeInTheDocument();
  });

  it("can cancel a fresh task after confirming", async () => {
    const api = installFakeApi({ tasks: [task({ id: 5 })] });
    const router = renderApp("/tasks/5");
    await userEvent.click(await screen.findByRole("button", { name: "Cancel this task" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, cancel" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/rooms/7"));
    expect(api.calls).toContain("DELETE /tasks/5");
  });

  it("cannot cancel a plain task after the 10 minute window", async () => {
    installFakeApi({
      me: ALEX,
      room: asMember,
      tasks: [task({ id: 5, created_at: new Date(Date.now() - 20 * 60_000).toISOString() })],
    });
    renderApp("/tasks/5");
    await screen.findByLabelText("Photo of the result");
    expect(screen.queryByRole("button", { name: "Cancel this task" })).not.toBeInTheDocument();
  });
});

describe("a task, as a helper", () => {
  it("just sends a photo: the owner will verify", async () => {
    const api = installFakeApi({ me: BLAKE, room: asMember, tasks: [task({ id: 5 })] });
    renderApp("/tasks/5");
    expect(await screen.findByText("I cleaned it for them")).toBeInTheDocument();
    expect(screen.queryByLabelText("Who should check it?")).not.toBeInTheDocument();
    await userEvent.upload(screen.getByLabelText("Photo of the result"), photoFile());
    await userEvent.click(screen.getByRole("button", { name: "Mark as done" }));
    expect(await screen.findByText(/Alex needs to check it/)).toBeInTheDocument();
    expect(api.forms["POST /tasks/5/complete"].has("verifier_id")).toBe(false);
  });
});

describe("a task waiting for review", () => {
  const waiting = (overrides = {}) =>
    task({ id: 5, status: "pending_review", completed_by: 2, verifier_id: 1, has_after_photo: true, ...overrides });

  it("lets the verifier approve", async () => {
    const api = installFakeApi({ tasks: [waiting()] });
    renderApp("/tasks/5");
    await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
    await waitFor(() => expect(api.calls).toContain("POST /tasks/5/approve"));
    await waitFor(() => expect(screen.getByText("Done")).toBeInTheDocument());
  });

  it("makes the verifier give a reason to send it back", async () => {
    const api = installFakeApi({ tasks: [waiting()] });
    renderApp("/tasks/5");
    await userEvent.click(await screen.findByRole("button", { name: "Not yet" }));
    expect(screen.getByRole("button", { name: "Send back" })).toBeDisabled();
    await userEvent.type(screen.getByLabelText("What is still wrong?"), "Still greasy");
    await userEvent.click(screen.getByRole("button", { name: "Send back" }));
    expect(await screen.findByText("Sent back: Still greasy")).toBeInTheDocument();
    expect(api.calls).toContain("POST /tasks/5/reject");
  });

  it("shows nothing to do for a plain member who is not the verifier", async () => {
    installFakeApi({ me: CASEY, room: asMember, tasks: [waiting()] });
    renderApp("/tasks/5");
    await screen.findByText(/Alex needs to check it/);
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel this task" })).not.toBeInTheDocument();
  });

  it("lets an admin step in, but not on their own work", async () => {
    installFakeApi({ me: BLAKE, room: { ...ROOM, my_role: "admin" }, tasks: [waiting({ verifier_id: 3 })] });
    renderApp("/tasks/5");
    await screen.findByText(/Casey needs to check it/);
    // Blake did the work (completed_by = 2), so Blake cannot approve it.
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  });

  it("lets an admin who did not do the work approve", async () => {
    installFakeApi({ me: CASEY, room: { ...ROOM, my_role: "admin" }, tasks: [waiting({ verifier_id: 1 })] });
    renderApp("/tasks/5");
    expect(await screen.findByRole("button", { name: "Approve" })).toBeInTheDocument();
  });
});

describe("the task page", () => {
  it("shows both photos from the protected endpoint", async () => {
    installFakeApi({ tasks: [task({ id: 5, status: "done", has_after_photo: true })] });
    renderApp("/tasks/5");
    expect(await screen.findByAltText("Before photo")).toHaveAttribute("src", "/api/tasks/5/photo/before");
    expect(screen.getByAltText("After photo")).toHaveAttribute("src", "/api/tasks/5/photo/after");
  });

  it("says when the photos have been removed by retention", async () => {
    installFakeApi({ tasks: [task({ id: 5, status: "done", has_before_photo: false })] });
    renderApp("/tasks/5");
    expect(await screen.findByText("Photos have been removed.")).toBeInTheDocument();
  });

  it("has no complete form for a log entry", async () => {
    installFakeApi({ tasks: [task({ id: 5, type: "log", status: "done" })] });
    renderApp("/tasks/5");
    await screen.findByText("Logged");
    expect(screen.queryByText("I cleaned it up")).not.toBeInTheDocument();
  });

  it("shows the history with names", async () => {
    installFakeApi({
      tasks: [task({ id: 5, status: "pending_review", completed_by: 2, verifier_id: 1 })],
      events: [
        { id: 1, actor_id: 1, from_status: null, to_status: "open", at: new Date().toISOString() },
        { id: 2, actor_id: 2, from_status: "open", to_status: "pending_review", at: new Date().toISOString() },
        { id: 3, actor_id: null, from_status: "pending_review", to_status: "done", at: new Date().toISOString() },
      ],
    });
    renderApp("/tasks/5");
    const history = (await screen.findByText("History")).closest("section")!;
    const [first, second, third] = within(history).getAllByRole("listitem");
    expect(first).toHaveTextContent("Alex posted it");
    expect(second).toHaveTextContent("Blake marked it waiting for review");
    expect(third).toHaveTextContent("the system marked it done");
  });

  it("says when the task does not exist", async () => {
    installFakeApi();
    renderApp("/tasks/999");
    expect(await screen.findByRole("alert")).toHaveTextContent("Task not found");
  });
});
