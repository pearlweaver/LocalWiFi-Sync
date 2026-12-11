import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import router from "../router";
import { ApiError, apiRequest } from "../api/client";
import { clearSession, session } from "../session/session";
import ConflictsView from "./ConflictsView.vue";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiRequest: vi.fn() };
});

const conflict = {
  id: 7,
  file_path: "notes.txt",
  main: { node_id: "bob-laptop", hash: "b".repeat(64) },
  other: { node_id: "alice-pc", hash: "a".repeat(64) },
  base_version: 4,
  created_at: "2026-12-11T10:00:00Z",
};

beforeEach(async () => {
  clearSession();
  session.user = { id: 1, name: "Alice", email: "alice@example.com" };
  session.ready = true;
  apiRequest.mockReset();
  apiRequest.mockResolvedValue([]);
  await router.push("/networks/1/conflicts");
  await router.isReady();
});

function mountConflicts() {
  return mount(ConflictsView, { global: { plugins: [router] } });
}

describe("ConflictsView", () => {
  it("lists open conflicts with both sides", async () => {
    apiRequest.mockResolvedValue([conflict]);
    const wrapper = mountConflicts();
    await flushPromises();
    expect(wrapper.text()).toContain("notes.txt");
    expect(wrapper.text()).toContain("bob-laptop");
    expect(wrapper.text()).toContain("alice-pc");
    expect(wrapper.text()).toContain("v4");
  });

  it("resolves keeping the other side", async () => {
    apiRequest.mockImplementation((path, options) => {
      if (options?.method === "POST") return Promise.resolve({ id: 7, status: "resolved" });
      return Promise.resolve([conflict]);
    });
    const wrapper = mountConflicts();
    await flushPromises();
    await wrapper.get("#keep-other-7").trigger("click");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/1/admin/conflicts/7/resolve", {
      method: "POST",
      body: { keep: "other" },
    });
  });

  it("resolves keeping the main side", async () => {
    apiRequest.mockImplementation((path, options) => {
      if (options?.method === "POST") return Promise.resolve({ id: 7, status: "resolved" });
      return Promise.resolve([conflict]);
    });
    const wrapper = mountConflicts();
    await flushPromises();
    await wrapper.get("#keep-main-7").trigger("click");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/1/admin/conflicts/7/resolve", {
      method: "POST",
      body: { keep: "main" },
    });
  });

  it("shows the empty state", async () => {
    const wrapper = mountConflicts();
    await flushPromises();
    expect(wrapper.text()).toContain("No open conflicts");
  });

  it("shows a retryable error", async () => {
    apiRequest.mockRejectedValue(new ApiError(500, "internal_error", "unexpected server error"));
    const wrapper = mountConflicts();
    await flushPromises();
    expect(wrapper.get("[role='alert']").text()).toContain("Couldn’t load conflicts");
  });

  it("redirects to login when the session expired", async () => {
    apiRequest.mockRejectedValue(new ApiError(401, "token_expired", "token expired"));
    mountConflicts();
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.expired).toBe("1");
  });
});
