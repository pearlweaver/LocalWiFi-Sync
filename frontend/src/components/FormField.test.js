import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import FormField from "./FormField.vue";

describe("FormField", () => {
  it("links the error message and marks the input invalid", () => {
    const wrapper = mount(FormField, {
      props: { id: "email", label: "Email", modelValue: "", error: "required" },
    });
    const input = wrapper.get("input");
    expect(input.attributes("aria-invalid")).toBe("true");
    expect(input.attributes("aria-describedby")).toBe("email-msg");
    expect(wrapper.get("#email-msg").attributes("role")).toBe("status");
    expect(wrapper.get("label").attributes("for")).toBe("email");
  });

  it("links a hint when there is no error", () => {
    const wrapper = mount(FormField, {
      props: { id: "phone", label: "Phone", modelValue: "", hint: "optional" },
    });
    expect(wrapper.get("input").attributes("aria-describedby")).toBe("phone-msg");
    expect(wrapper.get("input").attributes("aria-invalid")).toBeUndefined();
    expect(wrapper.get("#phone-msg").text()).toBe("optional");
  });

  it("emits the typed value", async () => {
    const wrapper = mount(FormField, {
      props: { id: "name", label: "Name", modelValue: "" },
    });
    await wrapper.get("input").setValue("Alice");
    expect(wrapper.emitted("update:modelValue")[0]).toEqual(["Alice"]);
  });
});
