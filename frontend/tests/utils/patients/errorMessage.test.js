/**
 * TEST SUITE (PATIENT ERROR MESSAGES)
 * Description: Unit tests for patient error message mapping helpers across HTTP and network statuses.
 * Responsibility: Verifies status-to-message translation for `createErrorMessage` (including custom conflict and validation overrides).
 * Independence: Uses Vitest parameterized `test.each` cases without external dependencies.
 */

//#region Import

// Testing
import { describe, expect, test } from "vitest";

// Utilities Under Test
import { createErrorMessage } from "../../../src/utils/patients/errorMessage.js";

//#endregion

//#region Tests

// Groups parameterized tests for patient error message helpers.
describe("patient errorMessage helpers", () => {
  // Checks createErrorMessage outputs across statuses and custom error message overrides.
  test.each([
    [401, undefined, "Your session has expired. Sign in again."],
    [403, undefined, "You do not have permission to register patients."],
    [404, undefined, "Record not found in the selected dataset."],
    [409, undefined, "A patient with this identifier already exists."],
    [409, "Custom duplicate patient", "Custom duplicate patient"],
    [
      422,
      undefined,
      "Check the patient identifier, dataset, record, and selected signals, then try again.",
    ],
    [422, "Custom invalid signal", "Custom invalid signal"],
    [503, undefined, "Unable to read the record file from the dataset catalog."],
    [0, undefined, "Unable to reach the server."],
    [500, undefined, "Unable to register the patient."],
  ])("createErrorMessage for status %i", (status, message, expected) => {
    expect(createErrorMessage({ status, message })).toBe(expected);
  });
});

//#endregion