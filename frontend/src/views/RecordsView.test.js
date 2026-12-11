import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import router from "../router";
import { ApiError, apiRequest } from "../api/client";
import { clearSession, session } from "../session/session";
import RecordsView from "./RecordsView.vue";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiRequest: vi.fn() };
});

const user = { id: 1, name: "Alice", email: "alice@example.com" };

beforeEach(async () => {
  clearSession();
  session.user = user;
  session.ready = true;
  apiRequest.mockReset();
  apiRequest.mockImplementation((path, options) => {
    if (path === "/records" && !options) return Promise.resolve([]);
    return Promise.reject(new ApiError(401, "not_authenticated", "login required"));
  });
  await router.push("/records");
  await router.isReady();
});

function mountRecords() {
  return mount(RecordsView, { global: { plugins: [router] } });
}

describe("RecordsView", () => {
  it("shows the empty state for an empty list", async () => {
    const wrapper = mountRecords();
    await flushPromises();
    expect(wrapper.text()).toContain("No records");
  });

  it("lists records from GET /records", async () => {
    apiRequest.mockResolvedValue([
      { id: 1, title: "Lab coordinator", phone: "+15551234567", created_at: "2026-12-10T09:00:00Z" },
    ]);
    const wrapper = mountRecords();
    await flushPromises();
    expect(wrapper.text()).toContain("Lab coordinator");
  });

  it("shows a retryable error on a failed request", async () => {
    apiRequest.mockRejectedValue(new ApiError(500, "internal_error", "unexpected server error"));
    const wrapper = mountRecords();
    await flushPromises();
    expect(wrapper.get("[role='alert']").text()).toContain("Couldn’t load records");
    apiRequest.mockResolvedValue([]);
    await wrapper.get("[role='alert'] button").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("No records");
  });

  it("creates a record and refreshes the list", async () => {
    apiRequest.mockImplementation((path, options) => {
      if (path === "/records" && options?.method === "POST") return Promise.resolve({ id: 2 });
      if (path === "/records") {
        return Promise.resolve([
          { id: 2, title: "Form 1", phone: "03001234567", created_at: "2026-12-11T09:00:00Z" },
        ]);
      }
      return Promise.reject(new ApiError(401, "not_authenticated", "login required"));
    });
    const wrapper = mountRecords();
    await flushPromises();
    await wrapper.get("#open-record-drawer").trigger("click");
    await wrapper.get("#record-title").setValue("Form 1");
    await wrapper.get("#record-phone").setValue("03001234567");
    await wrapper.get("#record-form").trigger("submit");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/records", {
      method: "POST",
      body: { title: "Form 1", phone: "03001234567" },
    });
    expect(wrapper.text()).toContain("Form 1");
  });

  it("omits an empty phone from the create body", async () => {
    apiRequest.mockImplementation((path, options) => {
      if (path === "/records" && options?.method === "POST") return Promise.resolve({ id: 2 });
      if (path === "/records") return Promise.resolve([]);
      return Promise.reject(new ApiError(401, "not_authenticated", "login required"));
    });
    const wrapper = mountRecords();
    await flushPromises();
    await wrapper.get("#open-record-drawer").trigger("click");
    await wrapper.get("#record-title").setValue("Form 2");
    await wrapper.get("#record-form").trigger("submit");
    await flushPromises();
    expect(apiRequest).toHaveBeenCalledWith("/records", { method: "POST", body: { title: "Form 2" } });
  });

  it("returns focus to the opener when the drawer closes", async () => {
    const wrapper = mount(RecordsView, { attachTo: document.body, global: { plugins: [router] } });
    await flushPromises();
    const opener = wrapper.get("#open-record-drawer");
    await opener.trigger("click");
    await flushPromises();
    expect(document.activeElement?.id).toBe("record-title");
    await wrapper.get("#close-record-drawer").trigger("click");
    await flushPromises();
    expect(document.activeElement?.id).toBe("open-record-drawer");
    wrapper.unmount();
  });
});
