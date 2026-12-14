export function listErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to view clinicians.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to load clinicians.";
}

export function createErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to create clinicians.";
  if (error.status === 409) return "A user with this email already exists.";
  if (error.status === 422) return "Check the name and the email, then try again.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to create the clinician.";
}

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

export function revokeErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to revoke clinicians.";
  if (error.status === 404) return "Clinician not found.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to revoke the clinician.";
}

export function deleteErrorMessage(error) {
  if (error.status === 401) return "Your session has expired. Sign in again.";
  if (error.status === 403) return "You do not have permission to delete clinicians.";
  if (error.status === 404) return "Clinician not found.";
  if (error.status === 409) return "Only a revoked account can be deleted.";
  if (error.status === 0) return "Unable to reach the server.";
  return "Unable to delete the clinician.";
}