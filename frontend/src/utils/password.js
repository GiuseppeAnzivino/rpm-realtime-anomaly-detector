/**
 * UTILITY (PASSWORD)
 * Description: Generates cryptographically random passwords using a uniform 64-character alphabet.
 * Responsibility: Uses Web Crypto `getRandomValues` with bitwise masking (`byte & 63`) to produce unbiased password strings meeting minimum length requirements.
 * Independence: Pure client utility relying on standard browser `crypto` APIs with no React or network dependencies.
 */

//#region Constants

/** Default generated password length required by the backend. */
export const PASSWORD_LENGTH = 12;

// 64 characters: a byte masked with 63 maps to the alphabet with no bias
const ALPHABET =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

//#endregion

//#region Password Generation

/**
 * Generate a random password with the browser's cryptographic generator.
 * The backend requires at least 12 characters.
 *
 * @returns {string} Generated password of `PASSWORD_LENGTH` characters.
 */
export function generatePassword() {
  const bytes = new Uint8Array(PASSWORD_LENGTH);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => ALPHABET[byte & 63]).join("");
}

//#endregion