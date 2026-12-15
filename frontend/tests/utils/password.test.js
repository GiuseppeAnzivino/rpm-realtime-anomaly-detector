/**
 * TEST SUITE (PASSWORD UTILS)
 * Description: Unit tests for `generatePassword` length, allowed character set, uniqueness, and `crypto.getRandomValues` usage.
 * Responsibility: Verifies output length against backend minimum, allowed alphanumeric/dash/underscore characters, distinct values across calls, and deterministic output when `crypto.getRandomValues` is spied.
 * Independence: Uses Vitest and `globalThis.crypto.getRandomValues` spying without external dependencies.
 */

//#region Import

// Testing
import { afterEach, describe, expect, it, vi } from "vitest";

// Utility & Constants Under Test
import { PASSWORD_LENGTH, generatePassword } from "../../src/utils/password";

//#endregion

//#region Lifecycle

afterEach(() => {
  vi.restoreAllMocks();
});

//#endregion

//#region Tests

// Groups unit tests for password generation behavior.
describe("generatePassword", () => {
  // Checks that the generated password matches PASSWORD_LENGTH and satisfies the minimum length of 12.
  it("is at least as long as the backend minimum", () => {
    expect(generatePassword()).toHaveLength(PASSWORD_LENGTH);
    expect(PASSWORD_LENGTH).toBeGreaterThanOrEqual(12);
  });

  // Checks that generated characters are restricted to A-Z, a-z, 0-9, '-', and '_'.
  it("uses only letters, digits, dash and underscore", () => {
    expect(generatePassword()).toMatch(/^[A-Za-z0-9_-]+$/);
  });

  // Checks that consecutive calls produce different passwords.
  it("returns a different password each time", () => {
    expect(generatePassword()).not.toBe(generatePassword());
  });

  // Checks that randomness comes from crypto.getRandomValues and maps zeroed bytes to 'A'.
  it("takes its randomness from the crypto generator", () => {
    const spy = vi.spyOn(globalThis.crypto, "getRandomValues").mockImplementation((bytes) => {
      bytes.fill(0);
      return bytes;
    });

    expect(generatePassword()).toBe("A".repeat(PASSWORD_LENGTH));
    expect(spy).toHaveBeenCalledOnce();
  });
});

//#endregion