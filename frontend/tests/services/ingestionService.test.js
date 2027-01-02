/**
 * TEST SUITE (INGESTION SERVICE)
 * Description: Unit tests for `ingestionService` HTTP requests, bearer authentication, payload mapping, and `IngestionError` handling.
 * Responsibility: Verifies GET /api/ingestion/records, GET /api/ingestion/patients, POST and GET /api/ingestion/records/seed, POST /api/ingestion/patients, and /api/ingestion/assignments/* request headers/bodies, responses, HTTP status and network error mapping, and non-JSON error fallbacks.
 * Independence: Uses Vitest and stubbed global `fetch` with synthetic JSON/HTTP `Response` objects without live network or backend calls.
 */

//#region Import

// Testing
import { afterEach, describe, expect, it, vi } from "vitest";

// Service & Error Under Test
import {
  assignClinicianToPatient,
  createPatient,
  getRecordSeedProgress,
  IngestionError,
  listAssignmentsForClinician,
  listAssignmentsForPatient,
  listPatients,
  listPatientsForClinician,
  listRecords,
  seedRecords,
  unassignClinicianFromPatient,
} from "../../src/services/ingestionService";

//#endregion

//#region Fixtures & Helpers

const CREATED_PATIENT = {
  patient_id: "pat-001",
  label: "P-004",
  record: "mitdb/100",
  signals: ["MLII", "V5"],
  state: "IDLE",
};

const SAMPLE_PATIENTS = [
  {
    patient_id: "11111111-2222-3333-4444-555555555555",
    label: "P-001",
    dataset_source: "mitdb",
    source_record: "100",
    signals: ["MLII", "V5"],
    ingestion_state: "IDLE",
    registered_at: "2026-12-17T10:00:00Z",
  },
];

const SAMPLE_RECORDS = [
  {
    record: "100",
    dataset_source: "MIT-BIH Arrhythmia",
    title: "MIT-BIH Arrhythmia record 100",
    description: "",
    signals: [{ code: "MLII", unit: "mV" }],
    sample_rate_hz: 360.0,
    sample_count: 650016,
    annotations: null,
    duration_seconds: 1805.6,
  },
];

const SEED_PROGRESS = {
  status: "running",
  current_source: "mitdb",
  processed: 1,
  total: 4,
  seeded_count: 1,
  skipped_count: 0,
  error: null,
};

const PATIENT_ID = "11111111-2222-3333-4444-555555555555";
const CLINICIAN_ID = "99999999-8888-7777-6666-555555555555";

const CREATED_ASSIGNMENT = {
  patient_id: PATIENT_ID,
  clinician_id: CLINICIAN_ID,
  assigned_at: "2026-12-17T12:00:00Z",
};

const CLINICIAN_ASSIGNMENTS = {
  clinician_id: CLINICIAN_ID,
  assignments: [CREATED_ASSIGNMENT],
};

const PATIENT_ASSIGNMENTS = {
  assignments: [CREATED_ASSIGNMENT],
};

/**
 * Stub global `fetch` with a mock function resolving to `response`.
 *
 * @param {Response} response - Fetch response object returned by the mock.
 * @returns {ReturnType<typeof vi.fn>} Configured Vitest mock function bound to `globalThis.fetch`.
 */
function mockFetch(response) {
  const fn = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fn);
  return fn;
}

/**
 * Build a JSON `Response` instance with the given HTTP status and payload.
 *
 * @param {number} status - HTTP status code.
 * @param {unknown} data - Serializable response body.
 * @returns {Response} JSON-encoded fetch `Response`.
 */
function jsonResponse(status, data) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

//#endregion

//#region Lifecycle

afterEach(() => {
  vi.unstubAllGlobals();
});

//#endregion

//#region Tests

// Groups unit tests for listing catalog records via GET /api/ingestion/records.
describe("listRecords", () => {
  // Checks that listRecords sends GET with Bearer auth and returns the record list.
  it("requests /api/ingestion/records with the bearer token and returns records", async () => {
    const fetchMock = mockFetch(jsonResponse(200, SAMPLE_RECORDS));

    const result = await listRecords("tok");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/ingestion/records")).toBe(true);
    expect(options.method).toBe("GET");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.body).toBeUndefined();
    expect(result).toEqual(SAMPLE_RECORDS);
  });

  // Checks that non-OK responses throw an IngestionError with status and detail.
  it("throws an IngestionError when listing records fails", async () => {
    mockFetch(jsonResponse(401, { detail: "Not authenticated" }));

    const error = await listRecords("tok").catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(401);
    expect(error.message).toBe("Not authenticated");
  });
});

// Groups unit tests for listing registered patients via GET /api/ingestion/patients.
describe("listPatients", () => {
  // Checks that listPatients sends GET with Bearer auth and returns the patient list.
  it("requests /api/ingestion/patients with the bearer token and returns patients", async () => {
    const fetchMock = mockFetch(jsonResponse(200, SAMPLE_PATIENTS));

    const result = await listPatients("tok");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/ingestion/patients")).toBe(true);
    expect(options.method).toBe("GET");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.body).toBeUndefined();
    expect(result).toEqual(SAMPLE_PATIENTS);
  });

  // Checks that non-OK responses throw an IngestionError with status and detail.
  it("throws an IngestionError when listing patients fails", async () => {
    mockFetch(jsonResponse(403, { detail: "Forbidden" }));

    const error = await listPatients("tok").catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(403);
    expect(error.message).toBe("Forbidden");
  });
});

// Groups unit tests for starting and polling catalog seeding via /api/ingestion/records/seed.
describe("seedRecords and getRecordSeedProgress", () => {
  // Checks that seedRecords sends POST /api/ingestion/records/seed with Bearer auth.
  it("posts to /api/ingestion/records/seed with the bearer token and returns progress", async () => {
    const fetchMock = mockFetch(jsonResponse(200, SEED_PROGRESS));

    const result = await seedRecords("tok");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/ingestion/records/seed")).toBe(true);
    expect(options.method).toBe("POST");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(result).toEqual(SEED_PROGRESS);
  });

  // Checks that getRecordSeedProgress sends GET /api/ingestion/records/seed with Bearer auth.
  it("gets /api/ingestion/records/seed with the bearer token and returns progress", async () => {
    const completed = { ...SEED_PROGRESS, status: "completed", processed: 4 };
    const fetchMock = mockFetch(jsonResponse(200, completed));

    const result = await getRecordSeedProgress("tok");

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/ingestion/records/seed")).toBe(true);
    expect(options.method).toBe("GET");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(result).toEqual(completed);
  });

  // Checks that unauthorized/forbidden responses throw IngestionError with status.
  it("throws an IngestionError when seed requests are forbidden", async () => {
    mockFetch(jsonResponse(403, { detail: "Admin role required" }));

    const error = await seedRecords("tok").catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(403);
    expect(error.message).toBe("Admin role required");
  });
});

// Groups unit tests for creating patients via POST /api/ingestion/patients.
describe("createPatient", () => {
  const NEW_PATIENT = {
    record: "mitdb/100",
    signals: ["MLII", "V5"],
    label: "P-004",
  };

  // Checks that createPatient posts record, signals, and label with Bearer auth and returns 201 payload.
  it("posts the payload with the bearer token and returns the created patient", async () => {
    const fetchMock = mockFetch(jsonResponse(201, CREATED_PATIENT));

    const result = await createPatient("tok", NEW_PATIENT);

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith("/api/ingestion/patients")).toBe(true);
    expect(options.method).toBe("POST");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(options.body)).toEqual({
      record: "mitdb/100",
      signals: ["MLII", "V5"],
      label: "P-004",
    });
    expect(result).toEqual(CREATED_PATIENT);
  });

  // Checks that a 404 response throws an IngestionError when the record is not in the dataset.
  it("throws an IngestionError with status 404 when record is not found", async () => {
    mockFetch(jsonResponse(404, { detail: "DatasetRecordNotFoundError" }));

    const error = await createPatient("tok", NEW_PATIENT).catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(404);
    expect(error.message).toBe("DatasetRecordNotFoundError");
  });

  // Checks that a 409 conflict throws an IngestionError when the patient label already exists.
  it("throws an IngestionError with status 409 on a duplicate patient label", async () => {
    mockFetch(jsonResponse(409, { detail: "DuplicatePatientError" }));

    const error = await createPatient("tok", NEW_PATIENT).catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(409);
    expect(error.message).toBe("DuplicatePatientError");
  });

  // Checks that a 422 validation error throws an IngestionError for invalid fields or signals.
  it("throws an IngestionError with status 422 on invalid payload or signals", async () => {
    mockFetch(jsonResponse(422, { detail: "InvalidSignalSelectionError" }));

    const error = await createPatient("tok", NEW_PATIENT).catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(422);
    expect(error.message).toBe("InvalidSignalSelectionError");
  });

  // Checks that a 422 validation error with non-string detail keeps a generic error message.
  it("keeps a generic message on a structured 422 validation error", async () => {
    mockFetch(jsonResponse(422, { detail: [{ msg: "field required" }] }));

    const error = await createPatient("tok", NEW_PATIENT).catch((e) => e);

    expect(error.status).toBe(422);
    expect(error.message).toBe("Request failed");
  });

  // Checks that a 503 response throws an IngestionError when the record file is unreadable.
  it("throws an IngestionError with status 503 when dataset file is unreadable", async () => {
    mockFetch(jsonResponse(503, { detail: "DatasetUnreadableError" }));

    const error = await createPatient("tok", NEW_PATIENT).catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(503);
    expect(error.message).toBe("DatasetUnreadableError");
  });

  // Checks that non-JSON error responses preserve status and fall back to "Request failed".
  it("uses a generic message when the error body is not JSON", async () => {
    mockFetch(new Response("Bad gateway", { status: 502 }));

    const error = await createPatient("tok", NEW_PATIENT).catch((e) => e);

    expect(error.status).toBe(502);
    expect(error.message).toBe("Request failed");
  });

  // Checks that a network rejection produces an IngestionError with status 0.
  it("reports status 0 when the gateway is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));

    const error = await createPatient("tok", NEW_PATIENT).catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(0);
  });
});

// Groups unit tests for clinician-patient assignment operations under /api/ingestion/assignments.
describe("assignments", () => {
  // Checks that assignClinicianToPatient posts clinician_id to /api/ingestion/assignments/patients/{patientId}.
  it("posts clinician_id with bearer token and returns created assignment", async () => {
    const fetchMock = mockFetch(jsonResponse(201, CREATED_ASSIGNMENT));

    const result = await assignClinicianToPatient("tok", PATIENT_ID, CLINICIAN_ID);

    const [url, options] = fetchMock.mock.calls[0];
    expect(url.endsWith(`/api/ingestion/assignments/patients/${PATIENT_ID}`)).toBe(true);
    expect(options.method).toBe("POST");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(options.body)).toEqual({ clinician_id: CLINICIAN_ID });
    expect(result).toEqual(CREATED_ASSIGNMENT);
  });

  // Checks that non-OK responses during assignment throw IngestionError.
  it("throws an IngestionError when assigning a clinician fails", async () => {
    mockFetch(jsonResponse(404, { detail: "PatientNotFoundError" }));

    const error = await assignClinicianToPatient("tok", PATIENT_ID, CLINICIAN_ID).catch(
      (e) => e
    );

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(404);
    expect(error.message).toBe("PatientNotFoundError");
  });

  // Checks that unassignClinicianFromPatient sends DELETE and returns null on 204.
  it("deletes assignment with bearer token and returns null on 204", async () => {
    const fetchMock = mockFetch(new Response(null, { status: 204 }));

    const result = await unassignClinicianFromPatient(
      "tok",
      PATIENT_ID,
      CLINICIAN_ID
    );

    const [url, options] = fetchMock.mock.calls[0];
    expect(
      url.endsWith(
        `/api/ingestion/assignments/patients/${PATIENT_ID}/clinicians/${CLINICIAN_ID}`
      )
    ).toBe(true);
    expect(options.method).toBe("DELETE");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.body).toBeUndefined();
    expect(result).toBeNull();
  });

  // Checks that listAssignmentsForClinician requests assignments for the given clinician.
  it("fetches clinician assignments with bearer token", async () => {
    const fetchMock = mockFetch(jsonResponse(200, CLINICIAN_ASSIGNMENTS));

    const result = await listAssignmentsForClinician("tok", CLINICIAN_ID);

    const [url, options] = fetchMock.mock.calls[0];
    expect(
      url.endsWith(`/api/ingestion/assignments/clinicians/${CLINICIAN_ID}`)
    ).toBe(true);
    expect(options.method).toBe("GET");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(result).toEqual(CLINICIAN_ASSIGNMENTS);
  });

  // Checks that listPatientsForClinician requests patients assigned to the given clinician.
  it("fetches patients assigned to a clinician with bearer token", async () => {
    const fetchMock = mockFetch(jsonResponse(200, SAMPLE_PATIENTS));

    const result = await listPatientsForClinician("tok", CLINICIAN_ID);

    const [url, options] = fetchMock.mock.calls[0];
    expect(
      url.endsWith(`/api/ingestion/assignments/clinicians/${CLINICIAN_ID}/patients`)
    ).toBe(true);
    expect(options.method).toBe("GET");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(result).toEqual(SAMPLE_PATIENTS);
  });

  // Checks that listAssignmentsForPatient requests assignments for the given patient.
  it("fetches patient assignments with bearer token", async () => {
    const fetchMock = mockFetch(jsonResponse(200, PATIENT_ASSIGNMENTS));

    const result = await listAssignmentsForPatient("tok", PATIENT_ID);

    const [url, options] = fetchMock.mock.calls[0];
    expect(
      url.endsWith(`/api/ingestion/assignments/patients/${PATIENT_ID}`)
    ).toBe(true);
    expect(options.method).toBe("GET");
    expect(options.headers.Authorization).toBe("Bearer tok");
    expect(options.body).toBeUndefined();
    expect(result).toEqual(PATIENT_ASSIGNMENTS);
  });

  // Checks that non-OK responses when listing patient assignments throw IngestionError.
  it("throws an IngestionError when fetching patient assignments fails", async () => {
    mockFetch(jsonResponse(403, { detail: "Forbidden" }));

    const error = await listAssignmentsForPatient("tok", PATIENT_ID).catch((e) => e);

    expect(error).toBeInstanceOf(IngestionError);
    expect(error.status).toBe(403);
    expect(error.message).toBe("Forbidden");
  });
});

//#endregion
