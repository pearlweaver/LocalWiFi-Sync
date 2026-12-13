import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import StatePanel from "./StatePanel.vue";

describe("StatePanel", () => {
  it("uses role=alert only for the error state", () => {
    expect(mount(StatePanel, { props: { state: "error", title: "Failed" } }).attributes("role")).toBe("alert");
    expect(mount(StatePanel, { props: { state: "loading", title: "Loading" } }).attributes("role")).toBe("status");
  });

  it("announces loading and shows a spinner", () => {
    const wrapper = mount(StatePanel, { props: { state: "loading", title: "Loading records" } });
    expect(wrapper.attributes("aria-busy")).toBe("true");
    expect(wrapper.get(".spinner").attributes("aria-hidden")).toBe("true");
  });

  it("emits action when the button is pressed", async () => {
    const wrapper = mount(StatePanel, {
      props: { state: "error", title: "Failed", actionLabel: "Try again" },
    });
    await wrapper.get("button").trigger("click");
    expect(wrapper.emitted("action")).toHaveLength(1);
  });
});
