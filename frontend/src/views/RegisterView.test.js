import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import router from "../router";
import { ApiError } from "../api/client";
import { clearSession, session } from "../session/session";
import * as sessionApi from "../session/session";
import RegisterView from "./RegisterView.vue";

vi.mock("../session/session", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, register: vi.fn() };
});

beforeEach(async () => {
  clearSession();
  sessionApi.register.mockReset();
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ error: "not_authenticated", message: "login required" }),
    }),
  );
  await router.push("/register");
  await router.isReady();
});

async function submitRegister(wrapper) {
  await wrapper.get("#name").setValue("Alice Rahman");
  await wrapper.get("#email").setValue("alice@example.com");
  await wrapper.get("#password").setValue("correct-horse-12");
  await wrapper.get("#phone").setValue("+15551234567");
  await wrapper.get("form").trigger("submit");
  await flushPromises();
}

describe("RegisterView", () => {
  it("shows register field errors from the fields map", async () => {
    sessionApi.register.mockRejectedValue(
      new ApiError(400, "validation_error", "bad input", { name: "must not be empty" }),
    );
    const wrapper = mount(RegisterView, { global: { plugins: [router] } });
    await submitRegister(wrapper);
    expect(wrapper.get("#name").attributes("aria-invalid")).toBe("true");
    expect(wrapper.text()).toContain("must not be empty");
  });

  it("shows non-field errors as a form message", async () => {
    sessionApi.register.mockRejectedValue(new ApiError(400, "email_taken", "email is already registered"));
    const wrapper = mount(RegisterView, { global: { plugins: [router] } });
    await submitRegister(wrapper);
    expect(wrapper.text()).toContain("email is already registered");
  });

  it("goes to the account page after registering", async () => {
    sessionApi.register.mockImplementation(async () => {
      session.user = { id: 1, name: "Alice Rahman" };
      session.ready = true;
      return session.user;
    });
    const wrapper = mount(RegisterView, { global: { plugins: [router] } });
    await submitRegister(wrapper);
    expect(router.currentRoute.value.name).toBe("account");
  });
});
