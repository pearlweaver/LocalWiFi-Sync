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
