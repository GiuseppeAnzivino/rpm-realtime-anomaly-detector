/**
 * TEST SUITE (INGESTION SERVICE)
 * Description: Unit tests for `ingestionService` HTTP requests, bearer authentication, payload mapping, and `IngestionError` handling.
 * Responsibility: Verifies POST /api/ingestion/patients request headers/bodies, 201 creation responses, HTTP status and network error mapping, and non-JSON error fallbacks.
 * Independence: Uses Vitest and stubbed global `fetch` with synthetic JSON/HTTP `Response` objects without live network or backend calls.
 */

//#region Import

// Testing
import { afterEach, describe, expect, it, vi } from "vitest";

// Service & Error Under Test
import { createPatient, IngestionError } from "../../src/services/ingestionService";

//#endregion

//#region Fixtures & Helpers

const CREATED_PATIENT = {
  patient_id: "pat-001",
  label: "P-004",
  record: "mitdb/100",
  signals: ["MLII", "V5"],
  state: "IDLE",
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

//#endregion