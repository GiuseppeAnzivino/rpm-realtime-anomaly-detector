/**
 * UTILITY (JWT)
 * Description: Decodes JWT payloads client-side and extracts role claims without cryptographic signature verification.
 * Responsibility: Parses Base64URL JWT segments into JSON objects and safely reads string role claims for routing/UI decisions.
 * Independence: Pure utility module relying only on standard Web/JS APIs (`atob`, `TextDecoder`, `Uint8Array`).
 */

//#region JWT Parsing

/**
 * Read and decode the payload segment of a JWT without verifying its signature.
 *
 * The signature is NOT verified here: that is the backend's job. The frontend
 * only uses the payload to pick the right page.
 *
 * @param {string} token - Compact JWT string (`header.payload.signature`).
 * @returns {object|null} Decoded payload object, or `null` if malformed or unreadable.
 */
export function decodeJwt(token) {
  try {
    const payload = token.split(".")[1];
    const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
    const bytes = Uint8Array.from(atob(padded), (c) => c.charCodeAt(0));
    const parsed = JSON.parse(new TextDecoder().decode(bytes));
    // A valid JSON payload that is not an object (number, string, array) is not a claims set.
    return parsed !== null && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

/**
 * Extract the string `role` claim from a JWT payload.
 *
 * @param {string} token - Compact JWT string (`header.payload.signature`).
 * @returns {string|null} The `role` claim when present as a string, otherwise `null`.
 */
export function getRole(token) {
  const payload = decodeJwt(token);
  return typeof payload?.role === "string" ? payload.role : null;
}

//#endregion