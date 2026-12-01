import { afterEach, describe, expect, it, vi } from "vitest";

import { PASSWORD_LENGTH, generatePassword } from "../../src/utils/password";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("generatePassword", () => {
  it("is at least as long as the backend minimum", () => {
    expect(generatePassword()).toHaveLength(PASSWORD_LENGTH);
    expect(PASSWORD_LENGTH).toBeGreaterThanOrEqual(12);
  });

  it("uses only letters, digits, dash and underscore", () => {
    expect(generatePassword()).toMatch(/^[A-Za-z0-9_-]+$/);
  });

  it("returns a different password each time", () => {
    expect(generatePassword()).not.toBe(generatePassword());
  });

  it("takes its randomness from the crypto generator", () => {
    const spy = vi.spyOn(globalThis.crypto, "getRandomValues").mockImplementation((bytes) => {
      bytes.fill(0);
      return bytes;
    });

    expect(generatePassword()).toBe("A".repeat(PASSWORD_LENGTH));
    expect(spy).toHaveBeenCalledOnce();
  });
});