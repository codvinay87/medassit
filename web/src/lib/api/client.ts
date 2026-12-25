import {
  clearSession,
  getAccessToken,
  getRefreshToken,
  setSession,
  type SessionUser,
} from "@/lib/session";
import { parseApiError } from "@/lib/api/errors";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) {
    clearSession();
    return null;
  }
  const body = (await res.json()) as { access_token: string };
  const user = await fetchMe(body.access_token);
  if (!user) {
    clearSession();
    return null;
  }
  setSession({
    access_token: body.access_token,
    refresh_token: refresh,
    user,
  });
  return body.access_token;
}

async function fetchMe(accessToken: string): Promise<SessionUser | null> {
  const res = await fetch(`${API_BASE}/api/v1/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return null;
  return (await res.json()) as SessionUser;
}

export async function login(email: string, password: string): Promise<SessionUser> {
  const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const body = await res.json();
  if (!res.ok) {
    throw new Error(parseApiError(body, "Login failed"));
  }
  const user = await fetchMe(body.access_token);
  if (!user) throw new Error("Could not load your profile after login");
  setSession({
    access_token: body.access_token,
    refresh_token: body.refresh_token,
    user,
  });
  return user;
}

export function getApiBase() {
  return API_BASE;
}

type ApiFetchOptions = RequestInit & {
  auth?: boolean;
  retry?: boolean;
};

export async function apiFetch<T>(path: string, opts: ApiFetchOptions = {}): Promise<T> {
  const { auth = true, retry = true, headers, ...rest } = opts;
  const h = new Headers(headers);
  if (auth) {
    let token = getAccessToken();
    if (!token && retry) {
      if (!refreshPromise) {
        refreshPromise = refreshAccessToken().finally(() => {
          refreshPromise = null;
        });
      }
      token = await refreshPromise;
    }
    if (!token) {
      if (typeof window !== "undefined") window.location.href = "/login";
      throw new Error("Please sign in again");
    }
    h.set("Authorization", `Bearer ${token}`);
  }
  if (!h.has("Content-Type") && rest.body && !(rest.body instanceof FormData)) {
    h.set("Content-Type", "application/json");
  }
  let res = await fetch(`${API_BASE}${path}`, { ...rest, headers: h });
  if (res.status === 401 && auth && retry) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      h.set("Authorization", `Bearer ${newToken}`);
      res = await fetch(`${API_BASE}${path}`, { ...rest, headers: h });
    }
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(parseApiError(body, `Request failed (${res.status})`));
  }
  return body as T;
}