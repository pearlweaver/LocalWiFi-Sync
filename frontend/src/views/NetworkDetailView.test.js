import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import router from "../router";
import { ApiError, apiRequest } from "../api/client";
import { clearSession, session } from "../session/session";
import NetworkDetailView from "./NetworkDetailView.vue";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiRequest: vi.fn() };
});

const detail = {
  id: 1,
  name: "Home lab",
  description: "mesh",
  folder: "/srv/sync",
  visible: true,
  role: "user",
  created_at: "2026-12-01T10:00:00Z",
  member_count: 2,
  open_conflicts: 1,
};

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
  apiRequest.mockResolvedValue(detail);
  await router.push("/networks/1");
  await router.isReady();
});

function mountDetail() {
  return mount(NetworkDetailView, { global: { plugins: [router] } });
}

function mockApi({ network = detail, members = [], activity = [], requests = [], requestsError, conflicts = [], conflictError, patch, patchError } = {}) {
  apiRequest.mockImplementation((path, options) => {
    if (path === "/auth/me") return Promise.reject(new ApiError(401, "not_authenticated", "login required"));
    if (path === "/networks/1/members") return Promise.resolve(members);
    if (path === "/networks/1/activity") return Promise.resolve(activity);
    if (path.startsWith("/networks/1/admin/requests/") && options?.method === "POST") {
      return Promise.resolve({ id: 7, status: "approved" });
    }
    if (path === "/networks/1/admin/requests") {
      return requestsError ? Promise.reject(requestsError) : Promise.resolve(requests);
    }
    if (path.startsWith("/networks/1/admin/conflicts/") && options?.method === "POST") {
      return Promise.resolve({ id: 7, status: "resolved" });
    }
    if (path === "/networks/1/admin/conflicts") {
      return conflictError ? Promise.reject(conflictError) : Promise.resolve(conflicts);
    }
    if (path === "/networks/1" && options?.method === "PATCH") {
      return patchError ? Promise.reject(patchError) : Promise.resolve(patch ?? network);
    }
    return Promise.resolve(network);
  });
}

describe("NetworkDetailView", () => {
  it("renders a member's network details without admin controls", async () => {
    mockApi();
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.text()).toContain("Home lab");
    expect(wrapper.text()).toContain("/srv/sync");
    expect(wrapper.text()).toContain("2");
    expect(wrapper.find("#edit-network").exists()).toBe(false);
  });

  it("lets an admin edit name, description and visibility", async () => {
    mockApi({
      network: { ...detail, role: "admin" },
      patch: { ...detail, name: "Renamed", description: null, visible: false, role: "admin" },
    });
    const wrapper = mountDetail();
    await flushPromises();
    await wrapper.get("#edit-network").trigger("click");
    expect(wrapper.get("#edit-network-name").element.value).toBe("Home lab");
    await wrapper.get("#edit-network-name").setValue("Renamed");
    await wrapper.get("#edit-network-description").setValue("   ");
    await wrapper.get("#edit-network-visible").setValue(false);
    await wrapper.get("#edit-network-form").trigger("submit");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/1", {
      method: "PATCH",
      body: { name: "Renamed", description: null, visible: false },
    });
    expect(wrapper.text()).toContain("Renamed");
  });

  it("maps edit field errors onto the form", async () => {
    mockApi({
      network: { ...detail, role: "admin" },
      patchError: new ApiError(400, "validation_error", "invalid input", { name: "must not be empty" }),
    });
    const wrapper = mountDetail();
    await flushPromises();
    await wrapper.get("#edit-network").trigger("click");
    await wrapper.get("#edit-network-name").setValue("   ");
    await wrapper.get("#edit-network-form").trigger("submit");
    await flushPromises();
    expect(wrapper.get("#edit-network-name").attributes("aria-invalid")).toBe("true");
    expect(wrapper.text()).toContain("must not be empty");
  });

  it("retries a failed load", async () => {
    apiRequest.mockRejectedValueOnce(new ApiError(500, "internal_error", "unexpected server error"));
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.get("[role='alert']").text()).toContain("Couldn’t load network");
    mockApi();
    await wrapper.get("[role='alert'] button").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Home lab");
  });

  it("leaves a forbidden network to the app redirect", async () => {
    apiRequest.mockRejectedValue(new ApiError(403, "not_a_member", "not a member of this network"));
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.find("[role='alert']").exists()).toBe(false);
  });

  it("lists members with role and joined date, hiding emails from non-admins", async () => {
    mockApi({
      members: [
        { user_id: 1, name: "Alice", role: "admin", joined_at: "2026-12-01T10:00:00Z", email: null },
        { user_id: 2, name: "Bob", role: "user", joined_at: "2026-12-02T10:00:00Z", email: null },
      ],
    });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.text()).toContain("Alice");
    expect(wrapper.text()).toContain("Bob");
    expect(wrapper.text()).toContain("2026");
    expect(wrapper.text()).not.toContain("@example.com");
  });

  it("shows member emails to an admin", async () => {
    mockApi({
      network: { ...detail, role: "admin" },
      members: [
        { user_id: 1, name: "Alice", role: "admin", joined_at: "2026-12-01T10:00:00Z", email: "alice@example.com" },
      ],
    });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.text()).toContain("alice@example.com");
  });

  it("lets an admin approve a request and refreshes counts and members", async () => {
    const pending = {
      id: 7,
      user_id: 2,
      user_name: "Bob",
      user_email: "bob@example.com",
      folder: "/home/bob/Sync",
      created_at: "2026-12-02T10:00:00Z",
    };
    let requests = [pending];
    apiRequest.mockImplementation((path, options) => {
      if (path === "/networks/1") return Promise.resolve({ ...detail, role: "admin", member_count: requests.length + 1 });
      if (path === "/networks/1/members") return Promise.resolve([]);
      if (path.startsWith("/networks/1/admin/requests/") && options?.method === "POST") {
        requests = [];
        return Promise.resolve({ id: 7, status: "approved" });
      }
      if (path === "/networks/1/admin/requests") return Promise.resolve(requests);
      return Promise.resolve([]);
    });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.text()).toContain("Bob");
    expect(wrapper.text()).toContain("/home/bob/Sync");
    await wrapper.get("#approve-request-7").trigger("click");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/1/admin/requests/7", {
      method: "POST",
      body: { approve: true },
    });
    expect(wrapper.text()).toContain("No pending requests");
    expect(apiRequest.mock.calls.filter(([path]) => path === "/networks/1/members")).toHaveLength(2);
  });

  it("shows the error when a request was already decided and reloads the list", async () => {
    const pending = {
      id: 7,
      user_id: 2,
      user_name: "Bob",
      user_email: "bob@example.com",
      folder: "/home/bob/Sync",
      created_at: "2026-12-02T10:00:00Z",
    };
    let lists = 0;
    apiRequest.mockImplementation((path, options) => {
      if (path === "/networks/1") return Promise.resolve({ ...detail, role: "admin" });
      if (path === "/networks/1/members") return Promise.resolve([]);
      if (path.startsWith("/networks/1/admin/requests/") && options?.method === "POST")
        return Promise.reject(new ApiError(400, "already_decided", "join request was already decided"));
      if (path === "/networks/1/admin/requests") return Promise.resolve(lists++ === 0 ? [pending] : []);
      return Promise.resolve([]);
    });
    const wrapper = mountDetail();
    await flushPromises();
    await wrapper.get("#approve-request-7").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("join request was already decided");
    expect(lists).toBe(2);
  });

  it("disables decision buttons while a decision is in flight", async () => {
    const pending = {
      id: 7,
      user_id: 2,
      user_name: "Bob",
      user_email: "bob@example.com",
      folder: "/home/bob/Sync",
      created_at: "2026-12-02T10:00:00Z",
    };
    let release;
    apiRequest.mockImplementation((path, options) => {
      if (path === "/networks/1") return Promise.resolve({ ...detail, role: "admin" });
      if (path === "/networks/1/members") return Promise.resolve([]);
      if (path.startsWith("/networks/1/admin/requests/") && options?.method === "POST") {
        return new Promise((resolve) => {
          release = resolve;
        });
      }
      if (path === "/networks/1/admin/requests") return Promise.resolve([pending]);
      return Promise.resolve([]);
    });
    const wrapper = mountDetail();
    await flushPromises();
    await wrapper.get("#approve-request-7").trigger("click");
    expect(wrapper.get("#approve-request-7").attributes("disabled")).toBeDefined();
    expect(wrapper.get("#deny-request-7").attributes("disabled")).toBeDefined();
    release({ id: 7, status: "approved" });
    await flushPromises();
    expect(wrapper.get("#approve-request-7").attributes("disabled")).toBeUndefined();
  });

  it("does not render requests for a non-admin", async () => {
    apiRequest.mockImplementation((path) => Promise.resolve(path === "/networks/1" ? detail : []));
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.find("#requests-title").exists()).toBe(false);
  });

  it("lists open conflicts with both sides", async () => {
    mockApi({ network: { ...detail, role: "admin" }, conflicts: [conflict] });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.text()).toContain("notes.txt");
    expect(wrapper.text()).toContain("bob-laptop");
    expect(wrapper.text()).toContain("alice-pc");
    expect(wrapper.text()).toContain("v4");
  });

  it("resolves keeping the other side", async () => {
    mockApi({ network: { ...detail, role: "admin" }, conflicts: [conflict] });
    const wrapper = mountDetail();
    await flushPromises();
    await wrapper.get("#keep-other-7").trigger("click");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/1/admin/conflicts/7/resolve", {
      method: "POST",
      body: { keep: "other" },
    });
  });

  it("resolves keeping the main side", async () => {
    mockApi({ network: { ...detail, role: "admin" }, conflicts: [conflict] });
    const wrapper = mountDetail();
    await flushPromises();
    await wrapper.get("#keep-main-7").trigger("click");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/1/admin/conflicts/7/resolve", {
      method: "POST",
      body: { keep: "main" },
    });
  });

  it("shows the conflicts empty state", async () => {
    mockApi({ network: { ...detail, role: "admin" } });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.text()).toContain("No open conflicts");
  });

  it("shows a retryable conflict load error", async () => {
    mockApi({
      network: { ...detail, role: "admin" },
      conflictError: new ApiError(500, "internal_error", "unexpected server error"),
    });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.get("[role='alert']").text()).toContain("Couldn’t load conflicts");
  });

  it("redirects to login when the session expired while loading conflicts", async () => {
    mockApi({ network: { ...detail, role: "admin" }, conflictError: new ApiError(401, "token_expired", "token expired") });
    mountDetail();
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.expired).toBe("1");
  });

  it("does not render conflicts for a non-admin", async () => {
    mockApi();
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.find("#conflicts-title").exists()).toBe(false);
    expect(apiRequest).not.toHaveBeenCalledWith("/networks/1/admin/conflicts");
  });

  it("redirects to login when the session expired while loading requests", async () => {
    mockApi({
      network: { ...detail, role: "admin" },
      requestsError: new ApiError(401, "token_expired", "token expired"),
    });
    mountDetail();
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.expired).toBe("1");
  });

  it("redirects to login when the session expired while saving details", async () => {
    mockApi({
      network: { ...detail, role: "admin" },
      patchError: new ApiError(401, "token_expired", "token expired"),
    });
    const wrapper = mountDetail();
    await flushPromises();
    await wrapper.get("#edit-network").trigger("click");
    await wrapper.get("#edit-network-form").trigger("submit");
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.expired).toBe("1");
  });

  it("renders the network activity log for a member", async () => {
    mockApi({
      activity: [
        { id: 3, kind: "member_joined", actor_name: "Alice", subject_name: null, detail: null, created_at: "2026-12-02T10:00:00Z" },
        { id: 2, kind: "member_removed", actor_name: "Alice", subject_name: "Bob", detail: null, created_at: "2026-12-01T11:00:00Z" },
        { id: 1, kind: "conflict_resolved", actor_name: "Alice", subject_name: null, detail: "notes.txt", created_at: "2026-12-01T10:00:00Z" },
      ],
    });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.text()).toContain("Alice");
    expect(wrapper.text()).toContain("joined");
    expect(wrapper.text()).toContain("removed");
    expect(wrapper.text()).toContain("Bob");
    expect(wrapper.text()).toContain("notes.txt");
    expect(apiRequest.mock.calls.filter(([path]) => path === "/networks/1/activity")).toHaveLength(1);
    expect(wrapper.find(".activity-log").exists()).toBe(true);
  });

  it("reloads activity after a network edit", async () => {
    mockApi({ network: { ...detail, role: "admin" }, patch: { ...detail, name: "Renamed", role: "admin" } });
    const wrapper = mountDetail();
    await flushPromises();
    const before = apiRequest.mock.calls.filter(([path]) => path === "/networks/1/activity").length;
    await wrapper.get("#edit-network").trigger("click");
    await wrapper.get("#edit-network-form").trigger("submit");
    await flushPromises();
    const after = apiRequest.mock.calls.filter(([path]) => path === "/networks/1/activity").length;
    expect(after).toBe(before + 1);
  });

  it("shows the activity empty state", async () => {
    mockApi();
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.text()).toContain("No activity yet");
  });

  it("reloads activity after a request decision", async () => {
    const pending = { id: 7, user_id: 2, user_name: "Bob", user_email: "bob@example.com", folder: "/home/bob/Sync", created_at: "2026-12-02T10:00:00Z" };
    let requests = [pending];
    apiRequest.mockImplementation((path, options) => {
      if (path === "/networks/1") return Promise.resolve({ ...detail, role: "admin" });
      if (path === "/networks/1/members") return Promise.resolve([]);
      if (path === "/networks/1/activity") return Promise.resolve([]);
      if (path.startsWith("/networks/1/admin/requests/") && options?.method === "POST") { requests = []; return Promise.resolve({ id: 7, status: "approved" }); }
      if (path === "/networks/1/admin/requests") return Promise.resolve(requests);
      if (path === "/networks/1/admin/conflicts") return Promise.resolve([]);
      return Promise.resolve([]);
    });
    const wrapper = mountDetail();
    await flushPromises();
    const before = apiRequest.mock.calls.filter(([path]) => path === "/networks/1/activity").length;
    await wrapper.get("#approve-request-7").trigger("click");
    await flushPromises();
    const after = apiRequest.mock.calls.filter(([path]) => path === "/networks/1/activity").length;
    expect(after).toBe(before + 1);
  });

  it("lets an admin remove another member but not themselves", async () => {
    let members = [
      { user_id: 1, name: "Alice", role: "admin", joined_at: "2026-12-01T10:00:00Z", email: "alice@example.com" },
      { user_id: 2, name: "Bob", role: "user", joined_at: "2026-12-02T10:00:00Z", email: "bob@example.com" },
    ];
    apiRequest.mockImplementation((path, options) => {
      if (path === "/networks/1") return Promise.resolve({ ...detail, role: "admin", member_count: members.length });
      if (path === "/networks/1/members") return Promise.resolve(members);
      if (path === "/networks/1/members/2" && options?.method === "DELETE") {
        members = members.filter((m) => m.user_id !== 2);
        return Promise.resolve({ user_id: 2, removed: true });
      }
      return Promise.resolve([]);
    });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.find("#remove-member-1").exists()).toBe(false);
    await wrapper.get("#remove-member-2").trigger("click");
    expect(wrapper.text()).toContain("Remove Bob?");
    await wrapper.get("#cancel-remove-2").trigger("click");
    expect(wrapper.find("#confirm-remove-2").exists()).toBe(false);
    await wrapper.get("#remove-member-2").trigger("click");
    await wrapper.get("#confirm-remove-2").trigger("click");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/1/members/2", { method: "DELETE" });
    expect(wrapper.text()).not.toContain("bob@example.com");
  });

  it("hides the remove action from non-admins", async () => {
    mockApi({ members: [{ user_id: 2, name: "Bob", role: "user", joined_at: "2026-12-02T10:00:00Z", email: null }] });
    const wrapper = mountDetail();
    await flushPromises();
    expect(wrapper.find("#remove-member-2").exists()).toBe(false);
  });
});
