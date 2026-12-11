import { afterEach, describe, expect, it, vi } from "vitest";
import { mount, RouterLinkStub } from "@vue/test-utils";
import HomeView from "./HomeView.vue";
import { clearSession, session } from "../session/session";

afterEach(() => {
  clearSession();
  vi.unstubAllGlobals();
});

function mountHome() {
  return mount(HomeView, {
    global: {
      stubs: { RouterLink: RouterLinkStub },
    },
  });
}

describe("HomeView", () => {
  it("shows login and register actions to a signed-out visitor", () => {
    session.user = null;
    const wrapper = mountHome();
    const text = wrapper.text();
    expect(text).toContain("Login");
    expect(text).toContain("Register");
    expect(text).not.toContain("Your records");
  });

  it("shows networks and account actions to a signed-in user", () => {
    session.user = { id: 1, name: "Alice" };
    const wrapper = mountHome();
    const text = wrapper.text();
    expect(text).toContain("Your networks");
    expect(text).toContain("Your account");
    expect(text).not.toContain("Create account");
  });

  it("labels the peer count and activity log as previews", () => {
    session.user = null;
    const wrapper = mountHome();
    expect(wrapper.text().toLowerCase()).toContain("preview");
    expect(wrapper.get("[aria-label='Sync activity stream preview']")).toBeTruthy();
  });
});
