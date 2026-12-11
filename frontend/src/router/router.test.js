import { beforeEach, describe, expect, it, vi } from "vitest";
import router from "./index";
import { clearSession, session } from "../session/session";

describe("router guards", () => {
  beforeEach(async () => {
    clearSession();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ error: "not_authenticated", message: "login required" }),
      }),
    );
    await router.replace("/");
    await router.isReady();
  });

  it("redirects a protected route to login with a return path", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ error: "not_authenticated", message: "login required" }),
      }),
    );
    await router.push("/records");
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.redirect).toBe("/records");
  });

  it("redirects an authenticated guest route to records", async () => {
    session.user = { id: 1, name: "Alice" };
    session.ready = true;
    await router.push("/login");
    expect(router.currentRoute.value.name).toBe("records");
  });
});
