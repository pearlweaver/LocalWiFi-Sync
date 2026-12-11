import { afterEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import ActivityPanel from "./ActivityPanel.vue";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("ActivityPanel", () => {
  it("starts paused when reduced motion is preferred", () => {
    vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener() {}, removeEventListener() {} }));
    const wrapper = mount(ActivityPanel);
    expect(wrapper.get("button").attributes("aria-pressed")).toBe("false");
    expect(wrapper.text()).toContain("PLAY");
  });

  it("toggles pause and play", async () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
    const wrapper = mount(ActivityPanel);
    expect(wrapper.get("button").attributes("aria-pressed")).toBe("false");
    await wrapper.get("button").trigger("click");
    expect(wrapper.get("button").attributes("aria-pressed")).toBe("true");
    expect(wrapper.text()).toContain("PAUSE");
  });

  it("appends a sample row and emits tick while playing", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
    const wrapper = mount(ActivityPanel);
    await wrapper.get("button").trigger("click");
    const before = wrapper.findAll(".log-row").length;
    vi.advanceTimersByTime(3200);
    expect(wrapper.findAll(".log-row").length).toBe(Math.min(before + 1, 4));
    expect(wrapper.emitted("tick")).toHaveLength(1);
  });

  it("clears its interval on unmount", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
    const wrapper = mount(ActivityPanel);
    await wrapper.get("button").trigger("click");
    wrapper.unmount();
    vi.advanceTimersByTime(9600);
    expect(vi.getTimerCount()).toBe(0);
  });
});
