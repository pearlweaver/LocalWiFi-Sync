import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import App from "../App.vue";
import router from "../router";
import { clearSession, session } from "../session/session";
import ForbiddenView from "./ForbiddenView.vue";
import NotFoundView from "./NotFoundView.vue";

beforeEach(async () => {
  clearSession();
  session.ready = true;
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ error: "not_authenticated", message: "login required" }),
    }),
  );
});

describe("routes", () => {
  it("renders NotFound for an unknown path", async () => {
    await router.push("/does-not-exist");
    await router.isReady();
    expect(router.currentRoute.value.name).toBe("not-found");
    const wrapper = mount(NotFoundView, { global: { plugins: [router] } });
    expect(wrapper.text()).toContain("Page not found");
    expect(wrapper.get("a").attributes("href")).toBe("/");
  });

  it("renders the forbidden page on /forbidden", async () => {
    await router.push("/forbidden");
    expect(router.currentRoute.value.name).toBe("forbidden");
    const wrapper = mount(ForbiddenView, { global: { plugins: [router] } });
    expect(wrapper.text()).toContain("Forbidden");
    expect(wrapper.get("a").attributes("href")).toBe("/");
  });

  it("marks the active header link with aria-current", async () => {
    await router.push("/");
    const header = (await import("../components/SiteHeader.vue")).default;
    const wrapper = mount(header, { global: { plugins: [router] } });
    const home = wrapper.findAll("a").find((link) => link.text() === "HOME");
    expect(home.attributes("aria-current")).toBe("page");
  });

  it("routes a forbidden API response to /forbidden", async () => {
    await router.push("/");
    await router.isReady();
    const wrapper = mount(App, { global: { plugins: [router] } });
    window.dispatchEvent(new CustomEvent("api:forbidden"));
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("forbidden");
    wrapper.unmount();
  });
});
