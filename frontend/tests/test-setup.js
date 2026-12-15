/**
 * TEST SETUP (VITEST & TESTING LIBRARY)
 * Description: Global test environment setup registering jest-dom matchers and automatic DOM cleanup after each test.
 * Responsibility: Imports `@testing-library/jest-dom/vitest` matchers and registers an `afterEach` hook calling Testing Library `cleanup()`.
 * Independence: Runs inside the test runner environment without application-specific module dependencies.
 */

//#region Import

// Matchers & Cleanup
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

//#endregion

//#region Lifecycle

// Cleans up mounted DOM trees after each test case.
afterEach(() => {
  cleanup();
});

//#endregion