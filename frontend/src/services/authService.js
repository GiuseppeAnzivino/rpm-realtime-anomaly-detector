/**
 * SERVICE (AUTH SERVICE)
 * Description: HTTP client for authentication and clinician account management endpoints.
 * Responsibility: Sends requests to /api/auth routes, normalizes network and API errors into AuthError, and parses JSON responses.
 * Independence: Uses native fetch and Vite environment configuration without coupling to React state or context.
 */

//#region Constants

// Base URL of the backend service, defaulting to local development server.
const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

//#endregion

//#region Errors

/**
 * Error raised when an authentication or clinician management request fails.
 */
export class AuthError extends Error {
  /**
   * Create a new AuthError instance with a message and HTTP or transport status.
   *
   * @param {string} message - Human-readable error message.
   * @param {number} status - HTTP status code, or 0 when the server cannot be reached.
   */
  constructor(message, status) {
    super(message);
    this.name = "AuthError";
    // HTTP status, or 0 when the gateway could not be reached
    this.status = status;
  }
}

//#endregion

//#region Helpers

/**
 * Send an HTTP request to the /api/auth backend and return parsed JSON or null.
 *
 * @param {string} method - HTTP request method.
 * @param {string} path - Endpoint path appended to /api/auth.
 * @param {object} [options] - Optional request body and bearer token.
 * @param {object} [options.body] - Payload serialized as JSON when not undefined.
 * @param {string} [options.token] - Bearer access token for authenticated endpoints.
 * @returns {Promise<object | null>} Parsed response payload, or null for 204 responses.
 * @throws {AuthError} When the server cannot be reached or responds with a non-OK status.
 */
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

//#endregion

//#region Requests

/**
 * Authenticate a user with email and password.
 *
 * @param {string} email - Account email address.
 * @param {string} password - Account password.
 * @returns {Promise<object>} Token payload returned by the login endpoint.
 * @throws {AuthError} When authentication fails or the server is unreachable.
 */
export function login(email, password) {
  return request("POST", "/login", { body: { email, password } });
}

/**
 * Exchange a refresh token for a new token pair.
 *
 * @param {string} refreshToken - Stored refresh token.
 * @returns {Promise<object>} Refreshed token payload.
 * @throws {AuthError} When refresh fails or the server is unreachable.
 */
export function refresh(refreshToken) {
  return request("POST", "/refresh", { body: { refresh_token: refreshToken } });
}

/**
 * Invalidate a session using its refresh token.
 *
 * @param {string} refreshToken - Active refresh token to revoke on logout.
 * @returns {Promise<object | null>} Response payload or null for 204 No Content.
 * @throws {AuthError} When the logout request fails or the server is unreachable.
 */
export function logout(refreshToken) {
  return request("POST", "/logout", { body: { refresh_token: refreshToken } });
}

/**
 * Fetch the list of clinician accounts.
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @returns {Promise<object>} List response from the clinicians endpoint.
 * @throws {AuthError} When listing fails or the server is unreachable.
 */
export function listClinicians(accessToken) {
  return request("GET", "/clinicians", { token: accessToken });
}

/**
 * Create a new clinician account.
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @param {object} payload - Clinician creation fields.
 * @param {string} payload.email - New clinician email address.
 * @param {string} payload.fullName - New clinician full name.
 * @param {string} payload.password - Initial password for the clinician account.
 * @returns {Promise<object>} Created clinician record.
 * @throws {AuthError} When creation fails or the server is unreachable.
 */
export function createClinician(accessToken, { email, fullName, password }) {
  return request("POST", "/clinicians", {
    token: accessToken,
    body: { email, full_name: fullName, password },
  });
}

/**
 * Update a clinician.
 *
 * Only the fields that are present are sent, so an omitted field is left unchanged by the backend.
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @param {string} userId - Identifier of the clinician to update.
 * @param {object} fields - Optional clinician fields to update.
 * @param {string} [fields.email] - Updated email address.
 * @param {string} [fields.fullName] - Updated full name.
 * @param {string} [fields.password] - Updated password.
 * @returns {Promise<object>} Updated clinician record.
 * @throws {AuthError} When the update fails or the server is unreachable.
 */
export function updateClinician(accessToken, userId, { email, fullName, password }) {
  const body = {};
  if (email !== undefined) body.email = email;
  if (fullName !== undefined) body.full_name = fullName;
  if (password !== undefined) body.password = password;
  return request("PATCH", `/clinicians/${userId}`, { token: accessToken, body });
}

/**
 * Revoke a clinician account (idempotent, answers 204).
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @param {string} userId - Identifier of the clinician to revoke.
 * @returns {Promise<object | null>} Response payload or null for 204 No Content.
 * @throws {AuthError} When revocation fails or the server is unreachable.
 */
export function revokeClinician(accessToken, userId) {
  return request("POST", `/clinicians/${userId}/revoke`, { token: accessToken });
}

/**
 * Delete a revoked clinician account for good (answers 204).
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @param {string} userId - Identifier of the clinician to delete.
 * @returns {Promise<object | null>} Response payload or null for 204 No Content.
 * @throws {AuthError} When deletion fails or the server is unreachable.
 */
export function deleteClinician(accessToken, userId) {
  return request("DELETE", `/clinicians/${userId}`, { token: accessToken });
}

//#endregion