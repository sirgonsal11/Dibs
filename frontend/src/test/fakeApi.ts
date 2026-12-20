import type {
  AppNotification,
  Invite,
  Member,
  MemberStats,
  RoomDetail,
  RoomSummary,
  Task,
  TaskEvent,
} from "../api/types";

/** A small in-memory backend for the screen tests: enough rules to drive the flows. */
export interface FakeApi {
  calls: string[];
  forms: Record<string, FormData>;
  state: {
    me: { id: number; email: string; display_name: string } | null;
    rooms: RoomSummary[];
    room: RoomDetail;
    members: Member[];
    invites: Invite[];
    tasks: Task[];
    events: TaskEvent[];
    joinStatus: "active" | "pending";
    stats: MemberStats[];
    notifications: AppNotification[];
  };
}

export const ROOM: RoomDetail = {
  id: 7,
  name: "Flat 4B",
  created_by: 1,
  created_at: "2026-12-01T10:00:00+00:00",
  my_role: "owner",
  settings: {
    due_hours: 24,
    retention_days: 7,
    require_verification: true,
    auto_approve_hours: 24,
    join_approval: false,
  },
};

export function member(id: number, name: string, role: Member["role"] = "member"): Member {
  return {
    user_id: id,
    display_name: name,
    role,
    status: "active",
    joined_at: "2026-12-01T10:00:00+00:00",
    promoted_by: null,
  };
}

export function task(overrides: Partial<Task> = {}): Task {
  return {
    id: 100,
    room_id: 7,
    type: "pending",
    category: "dishes",
    note: "",
    reporter_id: 1,
    responsible_id: 1,
    status: "open",
    created_at: new Date(Date.now() - 3_600_000).toISOString(),
    due_at: new Date(Date.now() + 20 * 3_600_000).toISOString(),
    overdue: false,
    completed_by: null,
    verifier_id: null,
    completed_at: null,
    resolved_at: null,
    reject_reason: null,
    has_before_photo: true,
    has_after_photo: false,
    ...overrides,
  };
}

export function installFakeApi(initial: Partial<FakeApi["state"]> = {}): FakeApi {
  const api: FakeApi = {
    calls: [],
    forms: {},
    state: {
      me: { id: 1, email: "alex@example.com", display_name: "Alex" },
      rooms: [{ id: 7, name: "Flat 4B", role: "owner", status: "active" }],
      room: ROOM,
      members: [member(1, "Alex", "owner"), member(2, "Blake"), member(3, "Casey")],
      invites: [],
      tasks: [],
      events: [],
      joinStatus: "active",
      stats: [],
      notifications: [],
      ...initial,
    },
  };
  const json = (status: number, body?: unknown) =>
    new Response(body === undefined ? null : JSON.stringify(body), { status });

  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const path = url.replace("/api", "");
      const [route, query = ""] = path.split("?");
      const key = `${init?.method ?? "GET"} ${route}`;
      api.calls.push(key + (query ? `?${query}` : ""));
      const s = api.state;
      const body = typeof init?.body === "string" ? JSON.parse(init.body) : {};
      if (init?.body instanceof FormData) api.forms[key] = init.body;

      let match: RegExpMatchArray | null;
      if (key === "GET /me") return s.me ? json(200, s.me) : json(401, { detail: "Not logged in" });
      if (key === "GET /rooms") return json(200, s.rooms);
      if (key === "POST /rooms") {
        const created: RoomSummary = { id: 8, name: body.name, role: "owner", status: "active" };
        s.rooms = [...s.rooms, created];
        return json(201, created);
      }
      if (key === "POST /join") {
        if (body.token === "bad" || body.code === "ZZZZZZ") {
          return json(409, { detail: "This invite has expired" });
        }
        return json(200, { room_id: 7, role: "member", status: s.joinStatus });
      }
      if (key.startsWith("GET ") && route.match(/^\/rooms\/\d+$/)) {
        return json(200, s.room);
      }
      if (route.match(/^\/rooms\/\d+\/members$/)) return json(200, s.members);
      if (route.match(/^\/rooms\/\d+\/stats$/)) return json(200, s.stats);
      if (key === "PATCH /rooms/7/settings") {
        s.room = { ...s.room, settings: { ...s.room.settings, ...body } };
        return json(200, s.room.settings);
      }
      if (key === "DELETE /rooms/7") return json(204);
      if ((match = route.match(/^\/rooms\/\d+\/members\/(\d+)(\/approve)?$/))) {
        const id = Number(match[1]);
        if (match[2]) {
          s.members = s.members.map((m) => (m.user_id === id ? { ...m, status: "active" } : m));
        } else if (init?.method === "PATCH") {
          const me = s.members.find((m) => m.user_id === s.me!.id)!;
          s.members = s.members.map((m) =>
            m.user_id === id ? { ...m, role: body.role, promoted_by: me.user_id } : m,
          );
        } else {
          s.members = s.members.filter((m) => m.user_id !== id);
          return json(204);
        }
        return json(200, s.members.find((m) => m.user_id === id));
      }
      if (key === "GET /notifications") return json(200, s.notifications);
      if (key === "GET /notifications/unread-count") {
        return json(200, { unread: s.notifications.filter((n) => n.read_at === null).length });
      }
      if (key === "POST /notifications/read-all") {
        s.notifications = s.notifications.map((n) => ({ ...n, read_at: n.read_at ?? "2026-12-20T10:00:00+00:00" }));
        return json(200, { updated: 1 });
      }
      if ((match = route.match(/^\/notifications\/(\d+)\/read$/))) {
        s.notifications = s.notifications.map((n) =>
          n.id === Number(match![1]) ? { ...n, read_at: "2026-12-20T10:00:00+00:00" } : n,
        );
        return json(200, s.notifications.find((n) => n.id === Number(match![1])));
      }
      if (route.match(/^\/rooms\/\d+\/invites$/)) {
        if (init?.method === "POST") {
          const invite: Invite = {
            id: 50 + s.invites.length,
            room_id: 7,
            token: `tok${s.invites.length}`,
            code: "ABC234",
            expires_at: "2026-12-31T00:00:00+00:00",
            max_uses: null,
            uses: 0,
            revoked: false,
            active: true,
          };
          s.invites = [invite, ...s.invites];
          return json(201, invite);
        }
        return json(200, s.invites);
      }
      if ((match = route.match(/^\/invites\/(\d+)$/)) && init?.method === "DELETE") {
        s.invites = s.invites.map((i) =>
          i.id === Number(match![1]) ? { ...i, active: false, revoked: true } : i,
        );
        return json(204);
      }
      if (route.match(/^\/rooms\/\d+\/tasks$/)) {
        if (init?.method === "POST") {
          const form = init.body as FormData;
          const created = task({
            id: 200,
            category: form.get("category") as Task["category"],
            note: String(form.get("note")),
            type: form.get("type") as Task["type"],
          });
          s.tasks = [created, ...s.tasks];
          return json(201, created);
        }
        const status = new URLSearchParams(query).get("status");
        return json(200, status ? s.tasks.filter((t) => t.status === status) : s.tasks);
      }
      if ((match = route.match(/^\/tasks\/(\d+)$/))) {
        const found = s.tasks.find((t) => t.id === Number(match![1]));
        if (!found) return json(404, { detail: "Task not found" });
        if (init?.method === "DELETE") {
          Object.assign(found, { status: "cancelled" });
        }
        return json(200, found);
      }
      if ((match = route.match(/^\/tasks\/(\d+)\/events$/))) return json(200, s.events);
      if ((match = route.match(/^\/tasks\/(\d+)\/(complete|approve|reject)$/))) {
        const found = s.tasks.find((t) => t.id === Number(match![1]))!;
        if (match[2] === "complete") {
          const form = init!.body as FormData;
          Object.assign(found, {
            status: "pending_review",
            completed_by: s.me!.id,
            has_after_photo: true,
            verifier_id: form.get("verifier_id") ? Number(form.get("verifier_id")) : found.responsible_id,
          });
        }
        if (match[2] === "approve") Object.assign(found, { status: "done" });
        if (match[2] === "reject") {
          Object.assign(found, { status: "open", reject_reason: body.reason, has_after_photo: false });
        }
        return json(200, found);
      }
      return json(404, { detail: `No fake for ${key}` });
    }),
  );
  return api;
}
