import { beforeEach, describe, expect, it, vi } from "vitest";
import { clearSession, loadSession, login, register, session } from "./session";

describe("session", () => {
  beforeEach(() => {
    clearSession();
    vi.unstubAllGlobals();
  });

  it("loadSession clears the user on 401", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: false, status: 401, json: async () => ({ error: "not_authenticated", message: "login required" }) }),
    );
    await loadSession();
    expect(session.user).toBeNull();
    expect(session.ready).toBe(true);
  });

  it("login stores the returned user and name", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ id: 1, name: "Alice", email: "a@b.co" }) }),
    );
    await login("a@b.co", "correct-horse-12");
    expect(session.user.name).toBe("Alice");
  });

  it("register posts the name, email, password, and phone then logs in", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: true, status: 201, json: async () => ({ id: 1 }) })
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({ id: 1, name: "Alice" }) });
    vi.stubGlobal("fetch", fetchMock);
    await register({ name: "Alice", email: "a@b.co", password: "correct-horse-12", phone: "+15551234567" });
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "/api/v1/auth/register",
      expect.objectContaining({ method: "POST" }),
    );
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      name: "Alice",
      email: "a@b.co",
      password: "correct-horse-12",
      phone: "+15551234567",
    });
    expect(session.user.name).toBe("Alice");
  });

  it("logout clears the user even when the request fails", async () => {
    session.user = { id: 1, name: "Alice" };
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const { logout } = await import("./session");
    await logout();
    expect(session.user).toBeNull();
  });

  it("builds the expired-session redirect and clears the user", async () => {
    session.user = { id: 1, name: "Alice" };
    const { sessionExpiredRedirect } = await import("./session");
    expect(sessionExpiredRedirect("/account")).toEqual({
      name: "login",
      query: { redirect: "/account", expired: "1" },
    });
    expect(session.user).toBeNull();
  });
});
