/**
 * TEST SUITE (JWT UTILS)
 * Description: Unit tests for `decodeJwt` and `getRole` token parsing and role extraction helpers.
 * Responsibility: Verifies valid JWT payload decoding, base64url character and padding handling, malformed/empty/undefined token fallbacks, and role claim extraction.
 * Independence: Uses Vitest and synthetic base64url-encoded JWT strings without external dependencies.
 */

//#region Import

// Testing
import { describe, expect, it } from "vitest";

// Utilities Under Test
import { decodeJwt, getRole } from "../../src/utils/jwt";

//#endregion

//#region Fixtures & Helpers

/**
 * Encode a JSON-serializable object as an unpadded base64url string.
 *
 * @param {Record<string, unknown>} object - Plain object to serialize and encode.
 * @returns {string} Base64url-encoded string without trailing `=` padding.
 */
function base64Url(object) {
  return btoa(JSON.stringify(object))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

/**
 * Build a three-part JWT string with a standard header and custom payload.
 *
 * @param {Record<string, unknown>} payload - Claims object placed in the JWT payload segment.
 * @returns {string} Synthetic JWT token string.
 */
function makeToken(payload) {
  return `${base64Url({ alg: "HS256", typ: "JWT" })}.${base64Url(payload)}.signature`;
}

//#endregion

//#region Tests

// Groups unit tests for decoding JWT payload claims.
describe("decodeJwt", () => {
  // Checks that decodeJwt parses and returns the payload object of a well-formed JWT.
  it("returns the payload of a valid token", () => {
    const token = makeToken({ sub: "1", role: "admin", exp: 1900000000 });

    expect(decodeJwt(token)).toEqual({ sub: "1", role: "admin", exp: 1900000000 });
  });

  // Checks that base64url replacements (- and _) and omitted "=" padding decode properly.
  it("handles base64url characters and missing padding", () => {
    // "???>>>" encodes to "Pz8/Pj4+" in base64, which uses "+" and "/"
    const token = makeToken({ note: "???>>>" });

    expect(decodeJwt(token)).toEqual({ note: "???>>>" });
  });

  // Checks that malformed, empty, or undefined tokens return null instead of throwing.
  it("returns null for a malformed token", () => {
    expect(decodeJwt("not-a-token")).toBeNull();
    expect(decodeJwt("")).toBeNull();
    expect(decodeJwt(undefined)).toBeNull();
  });

  // Checks that a payload that is valid JSON but not an object is treated as an invalid token.
  it.each([
    ["json null", "null"],
    ["a json number", "1"],
    ["a json string", '"admin"'],
    ["a json array", "[]"],
    ["not json at all", "not json"],
  ])("returns null when the payload is %s", (_label, payload) => {
    const token = `x.${btoa(payload).replace(/=+$/, "")}.y`;

    expect(decodeJwt(token)).toBeNull();
  });
});

// Groups unit tests for extracting the role claim from a JWT.
describe("getRole", () => {
  // Checks that getRole returns the role claim when present in the token payload.
  it("returns the role claim", () => {
    expect(getRole(makeToken({ role: "clinician" }))).toBe("clinician");
  });

  // Checks that getRole returns null when the payload omits the role claim.
  it("returns null when the token has no role", () => {
    expect(getRole(makeToken({ sub: "1" }))).toBeNull();
  });

  // Checks that getRole returns null when given an invalid or non-JWT string.
  it("returns null for a malformed token", () => {
    expect(getRole("garbage")).toBeNull();
  });

  // Checks that getRole never throws and returns null for payloads that are not claims objects.
  it.each(["null", "1", '"admin"', "[]", "not json"])(
    "returns null for the payload %s",
    (payload) => {
      const token = `x.${btoa(payload).replace(/=+$/, "")}.y`;

      expect(getRole(token)).toBeNull();
    },
  );
});

//#endregion