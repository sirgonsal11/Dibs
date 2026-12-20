import { ApiError, messageFor, request } from "./client";

function respond(status: number, body?: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(body === undefined ? null : JSON.stringify(body), { status }),
    ),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("messageFor", () => {
  it("uses the text the backend sends", () => {
    expect(messageFor(409, "That email is already registered")).toBe(
      "That email is already registered",
    );
  });

  it("uses the first validation message and drops the technical prefix", () => {
    expect(messageFor(422, [{ msg: "Value error, Send either token or code" }])).toBe(
      "Send either token or code",
    );
  });

  it("falls back to something readable", () => {
    expect(messageFor(500, undefined)).toMatch(/our side/);
    expect(messageFor(401, undefined)).toBe("Please log in");
    expect(messageFor(418, undefined)).toBe("That did not work");
  });
});

describe("request", () => {
  it("sends JSON to /api and returns the response", async () => {
    respond(200, { id: 1 });
    await expect(request("/me")).resolves.toEqual({ id: 1 });
    expect(fetch).toHaveBeenCalledWith("/api/me", expect.objectContaining({ method: "GET" }));
  });

  it("posts a JSON body", async () => {
    respond(201, { id: 2 });
    await request("/auth/register", { method: "POST", body: { email: "a@b.co" } });
    const [, init] = vi.mocked(fetch).mock.calls[0];
    expect(init?.method).toBe("POST");
    expect(init?.body).toBe('{"email":"a@b.co"}');
    expect(init?.headers).toEqual({ "Content-Type": "application/json" });
  });

  it("returns nothing for 204", async () => {
    respond(204);
    await expect(request("/auth/logout", { method: "POST" })).resolves.toBeUndefined();
  });

  it("throws an ApiError with the status and message", async () => {
    respond(401, { detail: "Wrong email or password" });
    const error = await request<never>("/auth/login").catch((e: ApiError) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(401);
    expect(error.message).toBe("Wrong email or password");
  });

  it("copes with an error that is not JSON", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("Bad gateway", { status: 502 })));
    const error = await request<never>("/me").catch((e: ApiError) => e);
    expect(error.status).toBe(502);
    expect(error.message).toMatch(/our side/);
  });

  it("explains a network failure", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const error = await request<never>("/me").catch((e: ApiError) => e);
    expect(error.status).toBe(0);
    expect(error.message).toMatch(/reach the server/);
  });
});
