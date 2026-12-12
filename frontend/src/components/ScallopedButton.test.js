import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import ScallopedButton from "./ScallopedButton.vue";

describe("ScallopedButton", () => {
  it("emits click when the scalloped button is pressed", async () => {
    const wrapper = mount(ScallopedButton);
    await wrapper.get("button").trigger("click");
    expect(wrapper.emitted("click")).toHaveLength(1);
  });

  it("does not emit while disabled", async () => {
    const wrapper = mount(ScallopedButton, { props: { disabled: true } });
    await wrapper.get("button").trigger("click");
    expect(wrapper.emitted("click")).toBeUndefined();
    expect(wrapper.get("button").attributes("disabled")).toBeDefined();
  });
});
