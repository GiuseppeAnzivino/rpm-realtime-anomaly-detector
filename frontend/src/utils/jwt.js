// Reads the payload of a JWT. The signature is NOT verified here: that is the
// backend's job. The frontend only uses the payload to pick the right page.
export function decodeJwt(token) {
  try {
    const payload = token.split(".")[1];
    const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
    const bytes = Uint8Array.from(atob(padded), (c) => c.charCodeAt(0));
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    return null;
  }
}

export function getRole(token) {
  const payload = decodeJwt(token);
  return typeof payload?.role === "string" ? payload.role : null;
}