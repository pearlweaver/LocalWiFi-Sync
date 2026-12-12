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

function mockApi({ network = detail, members = [], patch, patchError } = {}) {
  apiRequest.mockImplementation((path, options) => {
    if (path === "/networks/1/members") return Promise.resolve(members);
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
});
