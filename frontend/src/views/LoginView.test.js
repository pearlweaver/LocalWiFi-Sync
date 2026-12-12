import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import router from "../router";
import { ApiError } from "../api/client";
import { clearSession, session } from "../session/session";
import * as sessionApi from "../session/session";
import LoginView from "./LoginView.vue";

vi.mock("../session/session", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, login: vi.fn() };
});

beforeEach(async () => {
  clearSession();
  sessionApi.login.mockReset();
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ error: "not_authenticated", message: "login required" }),
    }),
  );
  await router.push("/login");
  await router.isReady();
});

async function submitLogin(wrapper) {
  await wrapper.get("#email").setValue("alice@example.com");
  await wrapper.get("#password").setValue("correct-horse-12");
  await wrapper.get("form").trigger("submit");
  await flushPromises();
}

describe("LoginView", () => {
  it("shows the session-expired notice", async () => {
    await router.push("/login?expired=1");
    const wrapper = mount(LoginView, { global: { plugins: [router] } });
    expect(wrapper.text()).toContain("Session expired, sign in again.");
  });

  it("shows invalid credentials as a form error without redirecting", async () => {
    sessionApi.login.mockRejectedValue(new ApiError(401, "invalid_credentials", "invalid email or password"));
    const wrapper = mount(LoginView, { global: { plugins: [router] } });
    await submitLogin(wrapper);
    expect(wrapper.text()).toContain("invalid email or password");
    expect(router.currentRoute.value.name).toBe("login");
  });

  it("shows field errors under the matching input", async () => {
    sessionApi.login.mockRejectedValue(
      new ApiError(400, "validation_error", "bad input", { email: "must be a valid address" }),
    );
    const wrapper = mount(LoginView, { global: { plugins: [router] } });
    await submitLogin(wrapper);
    expect(wrapper.get("#email").attributes("aria-invalid")).toBe("true");
    expect(wrapper.get("#email-msg").text()).toBe("must be a valid address");
  });

  it("returns to the requested page after a successful login", async () => {
    sessionApi.login.mockImplementation(async () => {
      session.user = { id: 1, name: "Alice" };
      session.ready = true;
      return session.user;
    });
    await router.push("/login?redirect=/account");
    const wrapper = mount(LoginView, { global: { plugins: [router] } });
    await submitLogin(wrapper);
    expect(router.currentRoute.value.name).toBe("account");
  });
});
