import { reactive } from "vue";
import { apiRequest } from "../api/client";

export const session = reactive({
  user: null,
  ready: false,
});

export function clearSession() {
  session.user = null;
  session.ready = false;
}

export async function loadSession() {
  try {
    session.user = await apiRequest("/auth/me");
  } catch {
    session.user = null;
  } finally {
    session.ready = true;
  }
  return session.user;
}

export async function login(email, password) {
  session.user = await apiRequest("/auth/login", {
    method: "POST",
    body: { email, password },
  });
  session.ready = true;
  return session.user;
}

export async function register(payload) {
  await apiRequest("/auth/register", { method: "POST", body: payload });
  return login(payload.email, payload.password);
}

export async function logout() {
  try {
    await apiRequest("/auth/logout", { method: "POST" });
  } catch {
    // The local session is cleared even when the server cannot be reached.
  } finally {
    session.user = null;
    session.ready = true;
  }
}

export async function changePassword(currentPassword, newPassword) {
  const data = await apiRequest("/auth/change-password", {
    method: "POST",
    body: { current_password: currentPassword, new_password: newPassword },
  });
  return data.message;
}

export function sessionExpiredRedirect(currentPath) {
  clearSession();
  return {
    name: "login",
    query: { redirect: currentPath, expired: "1" },
  };
}
