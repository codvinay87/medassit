/** In-memory tokens only (R-135). Cleared on full page reload (R-137). */

export type SessionUser = {
  id: string;
  email: string;
  full_name: string;
  roles: string[];
};

type SessionState = {
  accessToken: string | null;
  refreshToken: string | null;
  user: SessionUser | null;
};

const state: SessionState = {
  accessToken: null,
  refreshToken: null,
  user: null,
};

export function setSession(tokens: {
  access_token: string;
  refresh_token: string;
  user: SessionUser;
}) {
  state.accessToken = tokens.access_token;
  state.refreshToken = tokens.refresh_token;
  state.user = tokens.user;
}

export function clearSession() {
  state.accessToken = null;
  state.refreshToken = null;
  state.user = null;
}

export function getAccessToken() {
  return state.accessToken;
}

export function getRefreshToken() {
  return state.refreshToken;
}

export function getSessionUser() {
  return state.user;
}

export function hasRole(role: string) {
  return state.user?.roles.includes(role) ?? false;
}