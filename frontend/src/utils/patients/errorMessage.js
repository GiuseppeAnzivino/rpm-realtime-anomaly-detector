/**
 * UTILITY (PATIENT ERROR MESSAGES)
 * Description: Maps patient management API errors to user-facing messages by operation and status code.
 * Responsibility: Translates HTTP/transport error statuses into localized English feedback for patient ingestion actions.
 * Independence: Pure helper module with no React or network dependencies.
 */

//#region Error Messages

/**
 * Resolve a user-facing error message when creating a patient fails.
 *
 * @param {object} error - Error object carrying an HTTP or transport status code and optional message.
 * @returns {string} Friendly error message for the create operation.
 */
export function createErrorMessage(error) {
  if (error?.status === 401) return "Your session has expired. Sign in again.";
  if (error?.status === 403) return "You do not have permission to register patients.";
  if (error?.status === 404) return "Record not found in the selected dataset.";
  if (error?.status === 409) {
    return error?.message || "A patient with this identifier already exists.";
  }
  if (error?.status === 422) {
    return (
      error?.message ||
      "Check the patient identifier, dataset, record, and selected signals, then try again."
    );
  }
  if (error?.status === 503) {
    return "Unable to read the record file from the dataset catalog.";
  }
  if (error?.status === 0) return "Unable to reach the server.";
  return "Unable to register the patient.";
}

//#endregion