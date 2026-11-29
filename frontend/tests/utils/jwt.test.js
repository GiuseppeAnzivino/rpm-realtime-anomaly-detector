import { describe, expect, it } from "vitest";

import { decodeJwt, getRole } from "../../src/utils/jwt";

function base64Url(object) {
  return btoa(JSON.stringify(object))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function makeToken(payload) {
  return `${base64Url({ alg: "HS256", typ: "JWT" })}.${base64Url(payload)}.signature`;
}

describe("decodeJwt", () => {
  it("returns the payload of a valid token", () => {
    const token = makeToken({ sub: "1", role: "admin", exp: 1900000000 });

    expect(decodeJwt(token)).toEqual({ sub: "1", role: "admin", exp: 1900000000 });
  });

  it("handles base64url characters and missing padding", () => {
    // "???>>>" encodes to "Pz8/Pj4+" in base64, which uses "+" and "/"
    const token = makeToken({ note: "???>>>" });

    expect(decodeJwt(token)).toEqual({ note: "???>>>" });
  });

  it("returns null for a malformed token", () => {
    expect(decodeJwt("not-a-token")).toBeNull();
    expect(decodeJwt("")).toBeNull();
    expect(decodeJwt(undefined)).toBeNull();
  });
});

describe("getRole", () => {
  it("returns the role claim", () => {
    expect(getRole(makeToken({ role: "clinician" }))).toBe("clinician");
  });

  it("returns null when the token has no role", () => {
    expect(getRole(makeToken({ sub: "1" }))).toBeNull();
  });

  it("returns null for a malformed token", () => {
    expect(getRole("garbage")).toBeNull();
  });
});