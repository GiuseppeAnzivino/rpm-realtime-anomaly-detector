import { describe, expect, test } from "vitest";
import {
  createErrorMessage,
  deleteErrorMessage,
  listErrorMessage,
  revokeErrorMessage,
  updateErrorMessage,
} from "../../../src/utils/clinicians/errorMessage.js";

describe("errorMessage helpers", () => {
  test.each([
    [401, "Your session has expired. Sign in again."],
    [403, "You do not have permission to view clinicians."],
    [0, "Unable to reach the server."],
    [500, "Unable to load clinicians."],
  ])("listErrorMessage for status %i", (status, expected) => {
    expect(listErrorMessage({ status })).toBe(expected);
  });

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

  test.each([
    [401, "Your session has expired. Sign in again."],
    [403, "You do not have permission to revoke clinicians."],
    [404, "Clinician not found."],
    [0, "Unable to reach the server."],
    [500, "Unable to revoke the clinician."],
  ])("revokeErrorMessage for status %i", (status, expected) => {
    expect(revokeErrorMessage({ status })).toBe(expected);
  });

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