/**
 * TEST SUITE (CLINICIAN ERROR MESSAGES)
 * Description: Unit tests for clinician error message mapping helpers across HTTP and network statuses.
 * Responsibility: Verifies status-to-message translation for `listErrorMessage`, `createErrorMessage`, `updateErrorMessage` (including custom conflict overrides), `revokeErrorMessage`, and `deleteErrorMessage`.
 * Independence: Uses Vitest parameterized `test.each` cases without external dependencies.
 */

//#region Import

// Testing
import { describe, expect, test } from "vitest";

// Utilities Under Test
import {
  createErrorMessage,
  deleteErrorMessage,
  listErrorMessage,
  revokeErrorMessage,
  updateErrorMessage,
} from "../../../src/utils/clinicians/errorMessage.js";

//#endregion

//#region Tests

// Groups parameterized tests for clinician error message helpers.
describe("errorMessage helpers", () => {
  // Checks listErrorMessage outputs for 401, 403, network (0), and 500 statuses.
  test.each([
    [401, "Your session has expired. Sign in again."],
    [403, "You do not have permission to view clinicians."],
    [0, "Unable to reach the server."],
    [500, "Unable to load clinicians."],
  ])("listErrorMessage for status %i", (status, expected) => {
    expect(listErrorMessage({ status })).toBe(expected);
  });

  // Checks createErrorMessage outputs for 401, 403, 409, 422, network (0), and 500 statuses.
  test.each([
    [401, "Your session has expired. Sign in again."],
    [403, "You do not have permission to create clinicians."],
    [409, "A user with this email already exists."],
    [422, "Check the name and the email, then try again."],
    [0, "Unable to reach the server."],
    [500, "Unable to create the clinician."],
  ])("createErrorMessage for status %i", (status, expected) => {
    expect(createErrorMessage({ status })).toBe(expected);
  });

  // Checks updateErrorMessage outputs across statuses and custom error message overrides.
  test.each([
    [401, undefined, "Your session has expired. Sign in again."],
    [403, undefined, "You do not have permission to edit clinicians."],
    [404, undefined, "Clinician not found."],
    [409, undefined, "The change conflicts with an existing account."],
    [409, "Custom conflict", "Custom conflict"],
    [422, undefined, "Check the name, the email and the password, then try again."],
    [0, undefined, "Unable to reach the server."],
    [500, undefined, "Unable to save the changes."],
  ])("updateErrorMessage for status %i", (status, message, expected) => {
    expect(updateErrorMessage({ status, message })).toBe(expected);
  });

  // Checks revokeErrorMessage outputs for 401, 403, 404, network (0), and 500 statuses.
  test.each([
    [401, "Your session has expired. Sign in again."],
    [403, "You do not have permission to revoke clinicians."],
    [404, "Clinician not found."],
    [0, "Unable to reach the server."],
    [500, "Unable to revoke the clinician."],
  ])("revokeErrorMessage for status %i", (status, expected) => {
    expect(revokeErrorMessage({ status })).toBe(expected);
  });

  // Checks deleteErrorMessage outputs for 401, 403, 404, 409, network (0), and 500 statuses.
  test.each([
    [401, "Your session has expired. Sign in again."],
    [403, "You do not have permission to delete clinicians."],
    [404, "Clinician not found."],
    [409, "Only a revoked account can be deleted."],
    [0, "Unable to reach the server."],
    [500, "Unable to delete the clinician."],
  ])("deleteErrorMessage for status %i", (status, expected) => {
    expect(deleteErrorMessage({ status })).toBe(expected);
  });
});

//#endregion