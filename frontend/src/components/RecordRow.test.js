import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import RecordRow, { maskPhone } from "./RecordRow.vue";

describe("maskPhone", () => {
  it("masks all but the last four digits", () => {
    expect(maskPhone("+15551234567")).toBe("+1 ••• ••• 4567");
    expect(maskPhone("03001234567")).toBe("••• ••• 4567");
  });

  it("returns null for empty values", () => {
    expect(maskPhone(null)).toBeNull();
    expect(maskPhone("")).toBeNull();
  });

  it("keeps short values readable", () => {
    expect(maskPhone("4567")).toBe("4567");
  });
});

describe("RecordRow", () => {
  it("renders the date, title, masked phone, and badge", () => {
    const wrapper = mount(RecordRow, {
      props: {
        record: { id: 1, title: "Lab coordinator", phone: "+15551234567", created_at: "2026-12-10T09:00:00Z" },
      },
    });
    const text = wrapper.text();
    expect(text).toContain("Lab coordinator");
    expect(text).toContain("+1 ••• ••• 4567");
    expect(text).toContain("2026.12.10");
    expect(text).toContain("FERNET");
    expect(text).toContain("#01");
    expect(text).not.toContain("+15551234567");
  });

  it("marks a record without a phone as a plain record", () => {
    const wrapper = mount(RecordRow, {
      props: { record: { id: 3, title: "Field test", phone: null, created_at: "2026-12-08T09:00:00Z" } },
    });
    expect(wrapper.text()).toContain("Phone: not provided");
    expect(wrapper.text()).toContain("RECORD");
    expect(wrapper.text()).toContain("#03");
  });
});
