import { afterEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import ActivityPanel from "./ActivityPanel.vue";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function stubMotion(reduced) {
  vi.stubGlobal("matchMedia", () => ({ matches: reduced, addEventListener() {}, removeEventListener() {} }));
}

describe("ActivityPanel", () => {
  it("starts paused when reduced motion is preferred", () => {
    stubMotion(true);
    const wrapper = mount(ActivityPanel);
    expect(wrapper.get("button").attributes("aria-pressed")).toBe("false");
    expect(wrapper.text()).toContain("PLAY");
  });

  it("starts playing by default", () => {
    stubMotion(false);
    const wrapper = mount(ActivityPanel);
    expect(wrapper.get("button").attributes("aria-pressed")).toBe("true");
    expect(wrapper.text()).toContain("PAUSE");
    wrapper.unmount();
  });

  it("toggles pause and play", async () => {
    stubMotion(false);
    const wrapper = mount(ActivityPanel);
    await wrapper.get("button").trigger("click");
    expect(wrapper.get("button").attributes("aria-pressed")).toBe("false");
    expect(wrapper.text()).toContain("PLAY");
    await wrapper.get("button").trigger("click");
    expect(wrapper.get("button").attributes("aria-pressed")).toBe("true");
    wrapper.unmount();
  });

  it("appends a sample row and emits tick while playing", () => {
    vi.useFakeTimers();
    stubMotion(false);
    const wrapper = mount(ActivityPanel);
    const before = wrapper.findAll(".log-row").length;
    vi.advanceTimersByTime(3200);
    expect(wrapper.findAll(".log-row").length).toBe(Math.min(before + 1, 4));
    expect(wrapper.emitted("tick")).toHaveLength(1);
    wrapper.unmount();
  });

  it("does not emit while paused under reduced motion", () => {
    vi.useFakeTimers();
    stubMotion(true);
    const wrapper = mount(ActivityPanel);
    vi.advanceTimersByTime(9600);
    expect(wrapper.emitted("tick")).toBeUndefined();
    wrapper.unmount();
  });

  it("clears its interval on unmount", () => {
    vi.useFakeTimers();
    stubMotion(false);
    const wrapper = mount(ActivityPanel);
    wrapper.unmount();
    vi.advanceTimersByTime(9600);
    expect(vi.getTimerCount()).toBe(0);
  });
});
