/**
 * UTILITY (CLINICIAN ERROR MESSAGES)
 * Description: Maps clinician management API errors to user-facing messages by operation and status code.
 * Responsibility: Translates HTTP/transport error statuses into localized English feedback for list, create, update, revoke, and delete actions.
 * Independence: Pure helper module with no React or network dependencies.
 */

//#region Error Messages

/**
 * Resolve a user-facing error message when listing clinician accounts fails.
 *
 * @param {object} error - Error object carrying an HTTP or transport status code.
 * @returns {string} Friendly error message for the list operation.
 */
export function listErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to view clinicians.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to load clinicians.";
}

/**
 * Resolve a user-facing error message when creating a clinician account fails.
 *
 * @param {object} error - Error object carrying an HTTP or transport status code.
 * @returns {string} Friendly error message for the create operation.
 */
export function createErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to create clinicians.";
  if (error.status === 409) return "A user with this email already exists.";
  if (error.status === 422) return "Check the name and the email, then try again.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to create the clinician.";
}

/**
 * Resolve a user-facing error message when updating a clinician account fails.
 *
 * @param {object} error - Error object carrying an HTTP or transport status code and optional message.
 * @returns {string} Friendly error message for the update operation.
 */
export function updateErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to edit clinicians.";
  if (error.status === 404) return "Clinician not found.";
  if (error.status === 409) {
    return error.message || "The change conflicts with an existing account.";
  }
  if (error.status === 422) return "Check the name, the email and the password, then try again.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to save the changes.";
}

/**
 * Resolve a user-facing error message when revoking a clinician account fails.
 *
 * @param {object} error - Error object carrying an HTTP or transport status code.
 * @returns {string} Friendly error message for the revoke operation.
 */
export function revokeErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to revoke clinicians.";
  if (error.status === 404) return "Clinician not found.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to revoke the clinician.";
}

/**
 * Resolve a user-facing error message when deleting a clinician account fails.
 *
 * @param {object} error - Error object carrying an HTTP or transport status code.
 * @returns {string} Friendly error message for the delete operation.
 */
export function deleteErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to delete clinicians.";
  if (error.status === 404) return "Clinician not found.";
  if (error.status === 409) return "Only a revoked account can be deleted.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to delete the clinician.";
}

//#endregion