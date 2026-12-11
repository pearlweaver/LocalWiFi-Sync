import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import router from "../router";
import { ApiError } from "../api/client";
import { apiRequest } from "../api/client";
import { changePassword, clearSession, logout, session } from "../session/session";
import AccountView from "./AccountView.vue";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiRequest: vi.fn() };
});

vi.mock("../session/session", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, changePassword: vi.fn(), logout: vi.fn() };
});

const user = {
  id: 1,
  name: "Alice Rahman",
  email: "alice@example.com",
  created_at: "2026-11-29T10:00:00Z",
};

beforeEach(async () => {
  clearSession();
  session.user = user;
  session.ready = true;
  apiRequest.mockReset();
  apiRequest.mockImplementation((path) =>
    path === "/networks"
      ? Promise.resolve([])
      : Promise.reject(new ApiError(401, "not_authenticated", "login required")),
  );
  changePassword.mockReset();
  logout.mockReset();
  logout.mockImplementation(async () => {
    session.user = null;
    session.ready = true;
  });
  await router.push("/account");
  await router.isReady();
});

function mountAccount() {
  return mount(AccountView, { global: { plugins: [router] } });
}

async function submitPassword(wrapper) {
  await wrapper.get("#current-password").setValue("old-password-12");
  await wrapper.get("#new-password").setValue("new-password-12");
  await wrapper.get("form").trigger("submit");
  await flushPromises();
}

describe("AccountView", () => {
  it("renders the account page with a single h1", async () => {
    const wrapper = mountAccount();
    await flushPromises();
    const headings = wrapper.findAll("h1");
    expect(headings).toHaveLength(1);
    expect(headings[0].text()).toContain("ACCOUNT");
  });

  it("shows network names and roles from GET /networks", async () => {
    apiRequest.mockResolvedValue([
      { id: 1, name: "Home lab", role: "admin", member_count: 2, open_conflicts: 0 },
    ]);
    const wrapper = mountAccount();
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks");
    expect(wrapper.text()).toContain("Home lab");
    expect(wrapper.text()).toContain("admin");
    expect(wrapper.text()).toContain("Alice Rahman");
  });

  it("shows an empty membership state", async () => {
    const wrapper = mountAccount();
    await flushPromises();
    expect(wrapper.text()).toContain("No networks yet");
  });

  it("shows a retryable membership error", async () => {
    apiRequest.mockRejectedValue(new ApiError(500, "internal_error", "unexpected server error"));
    const wrapper = mountAccount();
    await flushPromises();
    expect(wrapper.get("[role='alert']").text()).toContain("Couldn’t load networks");
    apiRequest.mockResolvedValue([{ id: 1, name: "Home lab", role: "admin", member_count: 1, open_conflicts: 0 }]);
    await wrapper.get("[role='alert'] button").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Home lab");
  });

  it("maps invalid_credentials to the current-password field", async () => {
    changePassword.mockRejectedValue(new ApiError(401, "invalid_credentials", "current password is wrong"));
    const wrapper = mountAccount();
    await flushPromises();
    await submitPassword(wrapper);
    expect(wrapper.get("#current-password").attributes("aria-invalid")).toBe("true");
    expect(wrapper.text()).toContain("current password is wrong");
  });

  it("redirects to login when the session expired", async () => {
    changePassword.mockRejectedValue(new ApiError(401, "token_expired", "token expired"));
    const wrapper = mountAccount();
    await flushPromises();
    await submitPassword(wrapper);
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.expired).toBe("1");
  });

  it("logs out and returns to the home page", async () => {
    const wrapper = mountAccount();
    await flushPromises();
    await wrapper.get("[aria-label='Log out']").trigger("click");
    await flushPromises();
    expect(logout).toHaveBeenCalled();
    expect(router.currentRoute.value.name).toBe("home");
  });
});
