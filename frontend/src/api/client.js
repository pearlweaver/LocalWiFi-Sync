export class ApiError extends Error {
  constructor(status, code, message, fields) {
    super(message || "The request failed.");
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.message = message || "The request failed.";
    this.fields = fields;
  }
}

export async function apiRequest(path, { method = "GET", body, signal } = {}) {
  const hasBody = body !== undefined;
  let response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      credentials: "same-origin",
      headers: hasBody ? { "Content-Type": "application/json" } : undefined,
      body: hasBody ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    throw new ApiError(0, "network_error", "The server did not answer.");
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    if (response.status === 403) {
      window.dispatchEvent(new CustomEvent("api:forbidden"));
    }
    throw new ApiError(
      response.status,
      payload?.error,
      payload?.message || "The request failed.",
      payload?.fields,
    );
  }
  return payload;
}
