import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import router from "../router";
import { ApiError, apiRequest } from "../api/client";
import { clearSession, session } from "../session/session";
import NetworksView from "./NetworksView.vue";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiRequest: vi.fn() };
});

beforeEach(async () => {
  clearSession();
  session.user = { id: 1, name: "Alice", email: "alice@example.com" };
  session.ready = true;
  apiRequest.mockReset();
  apiRequest.mockResolvedValue([]);
  await router.push("/networks");
  await router.isReady();
});

function mountNetworks() {
  return mount(NetworksView, { global: { plugins: [router] } });
}

describe("NetworksView", () => {
  it("lists your networks with role and folder", async () => {
    apiRequest.mockResolvedValue([
      { id: 1, name: "Home lab", description: "mesh", folder: "/srv/sync", visible: true, role: "admin", member_count: 2, open_conflicts: 0 },
    ]);
    const wrapper = mountNetworks();
    await flushPromises();
    expect(wrapper.text()).toContain("Home lab");
    expect(wrapper.text()).toContain("admin");
    expect(wrapper.text()).toContain("sync");
  });

  it("shows the empty state", async () => {
    apiRequest.mockResolvedValue([]);
    const wrapper = mountNetworks();
    await flushPromises();
    expect(wrapper.text()).toContain("No networks yet");
  });

  it("retries a failed list", async () => {
    apiRequest.mockRejectedValue(new ApiError(500, "internal_error", "unexpected server error"));
    const wrapper = mountNetworks();
    await flushPromises();
    expect(wrapper.get("[role='alert']").text()).toContain("Couldn’t load networks");
    apiRequest.mockResolvedValue([]);
    await wrapper.get("[role='alert'] button").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("No networks yet");
  });

  it("creates a network with all fields and the visibility checkbox", async () => {
    apiRequest.mockImplementation((path, options) =>
      options?.method === "POST" ? Promise.resolve({ id: 1 }) : Promise.resolve([]),
    );
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#open-create-network").trigger("click");
    await wrapper.get("#network-name").setValue("Home lab");
    await wrapper.get("#network-description").setValue("mesh");
    await wrapper.get("#network-folder").setValue("/srv/sync");
    await wrapper.get("#network-visible").setValue(false);
    await wrapper.get("#network-form").trigger("submit");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks", {
      method: "POST",
      body: { name: "Home lab", description: "mesh", folder: "/srv/sync", visible: false },
    });
  });

  it("omits a blank description", async () => {
    apiRequest.mockImplementation((path, options) =>
      options?.method === "POST" ? Promise.resolve({ id: 1 }) : Promise.resolve([]),
    );
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#open-create-network").trigger("click");
    await wrapper.get("#network-name").setValue("Home lab");
    await wrapper.get("#network-folder").setValue("/srv/sync");
    await wrapper.get("#network-form").trigger("submit");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks", {
      method: "POST",
      body: { name: "Home lab", folder: "/srv/sync", visible: true },
    });
  });

  it("shows create field errors from the backend", async () => {
    apiRequest.mockImplementation((path, options) => {
      if (options?.method === "POST") {
        return Promise.reject(new ApiError(400, "validation_error", "invalid input", { folder: "must not be empty" }));
      }
      return Promise.resolve([]);
    });
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#open-create-network").trigger("click");
    await wrapper.get("#network-name").setValue("Home lab");
    await wrapper.get("#network-form").trigger("submit");
    await flushPromises();
    expect(wrapper.get("#network-folder").attributes("aria-invalid")).toBe("true");
    expect(wrapper.text()).toContain("must not be empty");
  });

  it("redirects to login when the session expired", async () => {
    apiRequest.mockRejectedValue(new ApiError(401, "token_expired", "token expired"));
    mountNetworks();
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("login");
    expect(router.currentRoute.value.query.expired).toBe("1");
  });
});

function mockPaths(map) {
  apiRequest.mockImplementation((path, options) => {
    const key = options?.method ? `${options.method} ${path}` : path;
    return Promise.resolve(key in map ? map[key] : []);
  });
}

describe("NetworksView discovery and join", () => {
  it("requests to join a discovered network with a folder", async () => {
    mockPaths({
      "/networks/discover": [{ id: 2, name: "Lab", description: "", folder_name: "SyncShare", member_count: 1, requested: false }],
      "POST /networks/2/join-requests": { network_id: 2, status: "pending" },
    });
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#request-join-2").trigger("click");
    await wrapper.get("#request-folder").setValue("/home/joe/SyncShare");
    await wrapper.get("#request-form").trigger("submit");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/2/join-requests", {
      method: "POST",
      body: { folder: "/home/joe/SyncShare" },
    });
  });

  it("shows a pending badge for an already requested network", async () => {
    apiRequest.mockImplementation((path) => {
      if (path === "/networks/discover") {
        return Promise.resolve([
          { id: 2, name: "Lab", description: "", folder_name: "SyncShare", member_count: 1, requested: true },
        ]);
      }
      return Promise.resolve([]);
    });
    const wrapper = mountNetworks();
    await flushPromises();
    expect(wrapper.text()).toContain("Pending");
    expect(wrapper.find("#request-join-2").exists()).toBe(false);
  });

  it("joins by invite with the token and folder", async () => {
    mockPaths({ "POST /networks/join": { network_id: 1, role: "user" } });
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#open-join-invite").trigger("click");
    await wrapper.get("#invite-token").setValue("tok");
    await wrapper.get("#join-folder").setValue("/home/joe/SyncShare");
    await wrapper.get("#join-form").trigger("submit");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/join", {
      method: "POST",
      body: { token: "tok", folder: "/home/joe/SyncShare" },
    });
  });

  it("shows folder_mismatch under the folder field", async () => {
    apiRequest.mockImplementation((path, options) => {
      if (options?.method === "POST" && path === "/networks/join") {
        return Promise.reject(new ApiError(400, "folder_mismatch", "folder name must match the network folder"));
      }
      return Promise.resolve([]);
    });
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#open-join-invite").trigger("click");
    await wrapper.get("#invite-token").setValue("tok");
    await wrapper.get("#join-folder").setValue("/home/joe/Other");
    await wrapper.get("#join-form").trigger("submit");
    await flushPromises();
    expect(wrapper.get("#join-folder").attributes("aria-invalid")).toBe("true");
    expect(wrapper.text()).toContain("folder name must match the network folder");
  });
});

describe("NetworksView admin requests", () => {
  const adminNetwork = {
    id: 1,
    name: "Home lab",
    description: null,
    folder: "/srv/SyncShare",
    visible: true,
    role: "admin",
    member_count: 1,
    open_conflicts: 0,
  };

  it("shows pending requests and approves one", async () => {
    apiRequest.mockImplementation((path) => {
      if (path === "/networks") return Promise.resolve([adminNetwork]);
      if (path === "/networks/1/admin/requests") {
        return Promise.resolve([
          { id: 7, user_id: 2, user_name: "Joe", user_email: "joe@example.com", folder: "/home/joe/SyncShare", created_at: "2026-12-11T10:00:00Z" },
        ]);
      }
      if (path === "/networks/1/admin/requests/7") return Promise.resolve({ id: 7, status: "approved" });
      return Promise.resolve([]);
    });
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#manage-requests-1").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Joe");
    expect(wrapper.text()).toContain("/home/joe/SyncShare");
    await wrapper.get("#approve-request-7").trigger("click");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/networks/1/admin/requests/7", {
      method: "POST",
      body: { approve: true },
    });
  });

  it("only shows the requests button to admins", async () => {
    apiRequest.mockResolvedValue([{ ...adminNetwork, role: "user", member_count: 2 }]);
    const wrapper = mountNetworks();
    await flushPromises();
    expect(wrapper.find("#manage-requests-1").exists()).toBe(false);
  });

  it("disables decision buttons while a decision is in flight", async () => {
    const request = {
      id: 7,
      user_id: 2,
      user_name: "Joe",
      user_email: "joe@example.com",
      folder: "/home/joe/SyncShare",
      created_at: "2026-12-11T10:00:00Z",
    };
    let release;
    apiRequest.mockImplementation((path, options) => {
      if (path === "/networks") return Promise.resolve([adminNetwork]);
      if (path === "/networks/1/admin/requests") return Promise.resolve([request]);
      if (options?.method === "POST") {
        return new Promise((resolve) => {
          release = resolve;
        });
      }
      return Promise.resolve([]);
    });
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#manage-requests-1").trigger("click");
    await flushPromises();
    await wrapper.get("#approve-request-7").trigger("click");
    expect(wrapper.get("#approve-request-7").attributes("disabled")).toBeDefined();
    expect(wrapper.get("#deny-request-7").attributes("disabled")).toBeDefined();
    release({ id: 7, status: "approved" });
    await flushPromises();
    expect(wrapper.get("#approve-request-7").attributes("disabled")).toBeUndefined();
  });
});

describe("NetworksView drawers", () => {
  it("keeps only one of the create and join drawers open", async () => {
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#open-create-network").trigger("click");
    await flushPromises();
    expect(wrapper.get("#network-drawer").attributes("style") ?? "").not.toContain("display: none");
    await wrapper.get("#open-join-invite").trigger("click");
    await flushPromises();
    expect(wrapper.get("#network-drawer").attributes("style")).toContain("display: none");
    expect(wrapper.get("#join-drawer").attributes("style") ?? "").not.toContain("display: none");
    await wrapper.get("#open-create-network").trigger("click");
    await flushPromises();
    expect(wrapper.get("#join-drawer").attributes("style")).toContain("display: none");
    expect(wrapper.get("#network-drawer").attributes("style") ?? "").not.toContain("display: none");
  });

  it("renders the create drawer inside the networks section, before discover", async () => {
    const wrapper = mountNetworks();
    await flushPromises();
    await wrapper.get("#open-create-network").trigger("click");
    const html = wrapper.html();
    expect(html.indexOf('id="network-drawer"')).toBeLessThan(html.indexOf('id="discover-title"'));
  });
});
