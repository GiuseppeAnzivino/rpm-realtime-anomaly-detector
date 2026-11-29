const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class AuthError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "AuthError";
    // HTTP status, or 0 when the gateway could not be reached
    this.status = status;
  }
}

async function request(method, path, { body, token } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;

  const init = { method, headers };
  if (body !== undefined) init.body = JSON.stringify(body);

  let response;
  try {
    response = await fetch(`${API_URL}/api/auth${path}`, init);
  } catch {
    throw new AuthError("Unable to reach the server", 0);
  }

  if (!response.ok) {
    let detail = "Request failed";
    try {
      const data = await response.json();
      if (typeof data.detail === "string") detail = data.detail;
    } catch {
      // the error body was not JSON: keep the generic message
    }
    throw new AuthError(detail, response.status);
  }

  // logout and revoke answer 204 with no body
  return response.status === 204 ? null : response.json();
}

export function login(email, password) {
  return request("POST", "/login", { body: { email, password } });
}

export function refresh(refreshToken) {
  return request("POST", "/refresh", { body: { refresh_token: refreshToken } });
}

export function logout(refreshToken) {
  return request("POST", "/logout", { body: { refresh_token: refreshToken } });
}

export function listClinicians(accessToken) {
  return request("GET", "/clinicians", { token: accessToken });
}

export function createClinician(accessToken, { email, fullName, password }) {
  return request("POST", "/clinicians", {
    token: accessToken,
    body: { email, full_name: fullName, password },
  });
}

/**
 * Update a clinician. Only the fields that are present are sent,
 * so an omitted field is left unchanged by the backend.
 */
export function updateClinician(accessToken, userId, { email, fullName, password }) {
  const body = {};
  if (email !== undefined) body.email = email;
  if (fullName !== undefined) body.full_name = fullName;
  if (password !== undefined) body.password = password;
  return request("PATCH", `/clinicians/${userId}`, { token: accessToken, body });
}

/** Revoke a clinician account (idempotent, answers 204). */
export function revokeClinician(accessToken, userId) {
  return request("POST", `/clinicians/${userId}/revoke`, { token: accessToken });
}

/** Delete the revoked clinicians whose retention period has expired: {deleted: n}. */
export function purgeClinicians(accessToken) {
  return request("POST", "/clinicians/purge", { token: accessToken });
}

/** Days revoked accounts are kept: {revoked_retention_days: n | null}, null = disabled. */
export function getRetention(accessToken) {
  return request("GET", "/settings/retention", { token: accessToken });
}

/** Set the retention period in days, or null to disable the automatic purge. */
export function setRetention(accessToken, days) {
  return request("PUT", "/settings/retention", {
    token: accessToken,
    body: { revoked_retention_days: days },
  });
}