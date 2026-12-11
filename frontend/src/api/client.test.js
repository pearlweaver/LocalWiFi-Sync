import { describe, expect, it, vi } from "vitest";
import { ApiError, apiRequest } from "./client";

describe("apiRequest", () => {
  it("throws ApiError with status, code, and fields", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        json: async () => ({ error: "validation_error", message: "bad", fields: { email: "required" } }),
      }),
    );
    await expect(apiRequest("/auth/register", { method: "POST", body: {} })).rejects.toMatchObject({
      status: 400,
      code: "validation_error",
      fields: { email: "required" },
    });
  });

  it("sends relative /api/v1 URLs and JSON", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ ok: true }) });
    vi.stubGlobal("fetch", fetchMock);
    await apiRequest("/records", { method: "POST", body: { title: "t" } });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/records",
      expect.objectContaining({
        method: "POST",
        credentials: "same-origin",
        body: JSON.stringify({ title: "t" }),
        headers: { "Content-Type": "application/json" },
      }),
    );
  });

  it("maps a failed fetch to a network error ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(apiRequest("/auth/me")).rejects.toMatchObject({
      status: 0,
      code: "network_error",
      message: "The server did not answer.",
    });
    await expect(apiRequest("/auth/me")).rejects.toBeInstanceOf(ApiError);
  });
});
