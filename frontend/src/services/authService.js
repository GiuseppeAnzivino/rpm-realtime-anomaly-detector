const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class AuthError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "AuthError";
    // HTTP status, or 0 when the gateway could not be reached
    this.status = status;
  }
}

async function post(path, body) {
  let response;
  try {
    response = await fetch(`${API_URL}/api/auth${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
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

  // logout answers 204 with no body
  return response.status === 204 ? null : response.json();
}

export function login(email, password) {
  return post("/login", { email, password });
}

export function refresh(refreshToken) {
  return post("/refresh", { refresh_token: refreshToken });
}

export function logout(refreshToken) {
  return post("/logout", { refresh_token: refreshToken });
}