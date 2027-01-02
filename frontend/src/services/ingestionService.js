/**
 * SERVICE (INGESTION SERVICE)
 * Description: HTTP client for patient ingestion, assignment, and simulation management endpoints.
 * Responsibility: Sends requests to /api/ingestion routes, normalizes network and API errors into IngestionError, and parses JSON responses.
 * Independence: Uses native fetch and Vite environment configuration without coupling to React state or context.
 */

//#region Constants

// Base URL of the backend service, defaulting to local development server.
const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

//#endregion

//#region Errors

/**
 * Error raised when a patient ingestion, assignment, or simulation request fails.
 */
export class IngestionError extends Error {
  /**
   * Create a new IngestionError instance with a message and HTTP or transport status.
   *
   * @param {string} message - Human-readable error message.
   * @param {number} status - HTTP status code, or 0 when the server cannot be reached.
   */
  constructor(message, status) {
    super(message);
    this.name = "IngestionError";
    // HTTP status, or 0 when the gateway could not be reached
    this.status = status;
  }
}

//#endregion

//#region Helpers

/**
 * Send an HTTP request to the /api/ingestion backend and return parsed JSON or null.
 *
 * @param {string} method - HTTP request method.
 * @param {string} path - Endpoint path appended to /api/ingestion.
 * @param {object} [options] - Optional request body and bearer token.
 * @param {object} [options.body] - Payload serialized as JSON when not undefined.
 * @param {string} [options.token] - Bearer access token for authenticated endpoints.
 * @returns {Promise<object | null>} Parsed response payload, or null for 204 responses.
 * @throws {IngestionError} When the server cannot be reached or responds with a non-OK status.
 */
async function request(method, path, { body, token } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;

  const init = { method, headers };
  if (body !== undefined) init.body = JSON.stringify(body);

  let response;
  try {
    response = await fetch(`${API_URL}/api/ingestion${path}`, init);
  } catch {
    throw new IngestionError("Unable to reach the server", 0);
  }

  if (!response.ok) {
    let detail = "Request failed";
    try {
      const data = await response.json();
      if (typeof data.detail === "string") detail = data.detail;
    } catch {
      // the error body was not JSON: keep the generic message
    }
    throw new IngestionError(detail, response.status);
  }

  return response.status === 204 ? null : response.json();
}

//#endregion

//#region Requests

/**
 * List all available dataset records in the ingestion catalog.
 *
 * @param {string} accessToken - Authenticated user bearer access token.
 * @returns {Promise<object[]>} Serialized dataset records from the catalog.
 * @throws {IngestionError} When fetching records fails or the server is unreachable.
 */
export function listRecords(accessToken) {
  return request("GET", "/records", { token: accessToken });
}

/**
 * Trigger background seeding of the dataset record catalog.
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @returns {Promise<object>} Initial or current SeedProgressResponse snapshot.
 * @throws {IngestionError} When starting catalog seeding fails or the server is unreachable.
 */
export function seedRecords(accessToken) {
  return request("POST", "/records/seed", { token: accessToken });
}

/**
 * Fetch the current progress snapshot of the background catalog seeding job.
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @returns {Promise<object>} Current SeedProgressResponse snapshot.
 * @throws {IngestionError} When polling seed progress fails or the server is unreachable.
 */
export function getRecordSeedProgress(accessToken) {
  return request("GET", "/records/seed", { token: accessToken });
}

/**
 * Create a new patient for ingestion in IDLE state.
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @param {object} payload - Patient creation fields.
 * @param {string} payload.record - Target dataset record identifier.
 * @param {string[]} payload.signals - Requested signal names from the record.
 * @param {string} payload.label - Unique patient identifier label.
 * @returns {Promise<object>} Created patient payload (HTTP 201).
 * @throws {IngestionError} When patient creation fails or the server is unreachable.
 */
export function createPatient(accessToken, { record, signals, label }) {
  return request("POST", "/patients", {
    token: accessToken,
    body: { record, signals, label },
  });
}

/**
 * List all registered patients in the ingestion service.
 *
 * @param {string} accessToken - Administrator bearer access token.
 * @returns {Promise<object[]>} Serialized patient records.
 * @throws {IngestionError} When fetching patients fails or the server is unreachable.
 */
export function listPatients(accessToken) {
  return request("GET", "/patients", { token: accessToken });
}

/**
 * Assign a clinician to an existing patient.
 *
 * @param {string} accessToken - Bearer access token.
 * @param {string} patientId - Target patient UUID.
 * @param {string} clinicianId - Target clinician UUID.
 * @returns {Promise<object>} Created assignment payload (HTTP 201).
 * @throws {IngestionError} When assignment fails or the server is unreachable.
 */
export function assignClinicianToPatient(accessToken, patientId, clinicianId) {
  return request("POST", `/assignments/patients/${patientId}`, {
    token: accessToken,
    body: { clinician_id: clinicianId },
  });
}

/**
 * Remove a clinician-to-patient assignment.
 *
 * @param {string} accessToken - Bearer access token.
 * @param {string} patientId - Target patient UUID.
 * @param {string} clinicianId - Target clinician UUID.
 * @returns {Promise<null>} Resolves to null on HTTP 204.
 * @throws {IngestionError} When removal fails or the server is unreachable.
 */
export function unassignClinicianFromPatient(accessToken, patientId, clinicianId) {
  return request(
    "DELETE",
    `/assignments/patients/${patientId}/clinicians/${clinicianId}`,
    { token: accessToken }
  );
}

/**
 * List assignments for a given clinician.
 *
 * @param {string} accessToken - Bearer access token.
 * @param {string} clinicianId - Target clinician UUID.
 * @returns {Promise<object>} Clinician assignment list payload.
 * @throws {IngestionError} When fetching assignments fails or the server is unreachable.
 */
export function listAssignmentsForClinician(accessToken, clinicianId) {
  return request("GET", `/assignments/clinicians/${clinicianId}`, {
    token: accessToken,
  });
}

/**
 * List patients assigned to a given clinician.
 *
 * @param {string} accessToken - Bearer access token.
 * @param {string} clinicianId - Target clinician UUID.
 * @returns {Promise<object[]>} Assigned patient records.
 * @throws {IngestionError} When fetching assigned patients fails or the server is unreachable.
 */
export function listPatientsForClinician(accessToken, clinicianId) {
  return request("GET", `/assignments/clinicians/${clinicianId}/patients`, {
    token: accessToken,
  });
}

/**
- List clinician assignments for a given patient.
 *
- @param {string} accessToken - Bearer access token.
- @param {string} patientId - Target patient UUID.
- @returns {Promise<object>} PatientAssignmentListResponse payload.
- @throws {IngestionError} When fetching assignments fails or the server is unreachable.
 */
export function listAssignmentsForPatient(accessToken, patientId) {
  return request("GET", `/assignments/patients/${patientId}`, {
    token: accessToken,
  });
}

//#endregion