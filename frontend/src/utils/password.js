export const PASSWORD_LENGTH = 12;

// 64 characters: a byte masked with 63 maps to the alphabet with no bias
const ALPHABET =
  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

/**
 * Generate a random password with the browser's cryptographic generator.
 * The backend requires at least 12 characters.
 */
export function generatePassword() {
  const bytes = new Uint8Array(PASSWORD_LENGTH);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => ALPHABET[byte & 63]).join("");
}