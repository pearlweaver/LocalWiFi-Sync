import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import HeroStage from "./HeroStage.vue";

describe("HeroStage", () => {
  it("renders the panel bands without device silhouettes", () => {
    const wrapper = mount(HeroStage);
    expect(wrapper.find(".panel-sil").exists()).toBe(false);
    expect(wrapper.findAll(".panels > div")).toHaveLength(7);
  });

  it("renders seven mesh dots as SVG circles, alternating hot", () => {
    const wrapper = mount(HeroStage);
    const dots = wrapper.findAll(".mesh-dots circle");
    expect(dots).toHaveLength(7);
    expect(dots.filter((dot) => dot.classes("hot"))).toHaveLength(3);
  });

  it("runs the mesh pulse when pulseKey changes", async () => {
    const wrapper = mount(HeroStage, { props: { pulseKey: 0 } });
    await wrapper.setProps({ pulseKey: 1 });
    expect(wrapper.get(".mesh-pulse").classes()).toContain("run");
  });
});
