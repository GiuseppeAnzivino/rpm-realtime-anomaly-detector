/**
 * TEST SUITE (USE CATALOG SEED)
 * Description: Unit tests for `useCatalogSeed` background seeding trigger, polling loop, completion callback, and cleanup.
 * Responsibility: Verifies token guard, `seedRecords` start call, `getRecordSeedProgress` polling while running, terminal state stop, `onCompleted` callback, and error/unmount handling.
 * Independence: Uses Vitest, React Testing Library `renderHook`/`act`, and mocked `ingestionService`.
 */

//#region Import

import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

// Hook & Service Under Test
import { useCatalogSeed } from "../../src/hooks/useCatalogSeed.js";
import {
  getRecordSeedProgress,
  seedRecords,
} from "../../src/services/ingestionService.js";

//#endregion

//#region Mocks & Setup

vi.mock("../../src/services/ingestionService.js", () => ({
  seedRecords: vi.fn(),
  getRecordSeedProgress: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  vi.useRealTimers();
});

//#endregion

//#region Tests

describe("useCatalogSeed", () => {
  test("sets an error and does not call seedRecords when accessToken is missing", async () => {
    const { result } = renderHook(() => useCatalogSeed({ accessToken: null }));

    await act(async () => {
      const response = await result.current.startSeed();
      expect(response).toBeNull();
    });

    expect(seedRecords).not.toHaveBeenCalled();
    expect(result.current.error).toBe("Missing authentication token");
    expect(result.current.isStarting).toBe(false);
    expect(result.current.isPolling).toBe(false);
  });

  test("starts seeding, polls while running, and triggers onCompleted once when completed", async () => {
    vi.useFakeTimers();
    const onCompleted = vi.fn();

    seedRecords.mockResolvedValue({
      status: "running",
      current_source: "mitdb",
      processed: 10,
      total: 100,
      seeded_count: 10,
      skipped_count: 0,
      error: null,
    });

    getRecordSeedProgress
      .mockResolvedValueOnce({
        status: "running",
        current_source: "mitdb",
        processed: 50,
        total: 100,
        seeded_count: 50,
        skipped_count: 0,
        error: null,
      })
      .mockResolvedValueOnce({
        status: "completed",
        current_source: null,
        processed: 100,
        total: 100,
        seeded_count: 98,
        skipped_count: 2,
        error: null,
      });

    const { result } = renderHook(() =>
      useCatalogSeed({
        accessToken: "test-token",
        pollIntervalMs: 1000,
        onCompleted,
      })
    );

    await act(async () => {
      await result.current.startSeed();
    });

    expect(seedRecords).toHaveBeenCalledTimes(1);
    expect(seedRecords).toHaveBeenCalledWith("test-token");
    expect(result.current.progress?.status).toBe("running");
    expect(result.current.isPolling).toBe(true);

    // First poll: still running -> schedules another poll
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });

    expect(getRecordSeedProgress).toHaveBeenCalledTimes(1);
    expect(result.current.progress?.processed).toBe(50);
    expect(result.current.isPolling).toBe(true);

    // Second poll: completed -> stops polling and calls onCompleted once
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });

    expect(getRecordSeedProgress).toHaveBeenCalledTimes(2);
    expect(result.current.progress?.status).toBe("completed");
    expect(result.current.isPolling).toBe(false);
    expect(onCompleted).toHaveBeenCalledTimes(1);

    // Advancing more timers does not trigger additional polls
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(getRecordSeedProgress).toHaveBeenCalledTimes(2);
  });

  test("exposes error when starting seed fails", async () => {
    seedRecords.mockRejectedValue(new Error("Seed endpoint unavailable"));

    const { result } = renderHook(() =>
      useCatalogSeed({ accessToken: "test-token" })
    );

    await act(async () => {
      await result.current.startSeed();
    });

    expect(result.current.error).toBe("Seed endpoint unavailable");
    expect(result.current.isStarting).toBe(false);
    expect(result.current.isPolling).toBe(false);
  });

  test("stops polling and cleans up timer on unmount", async () => {
    vi.useFakeTimers();

    seedRecords.mockResolvedValue({
      status: "running",
      current_source: "mitdb",
      processed: 1,
      total: 10,
      seeded_count: 1,
      skipped_count: 0,
      error: null,
    });

    getRecordSeedProgress.mockResolvedValue({
      status: "running",
      current_source: "mitdb",
      processed: 2,
      total: 10,
      seeded_count: 2,
      skipped_count: 0,
      error: null,
    });

    const { result, unmount } = renderHook(() =>
      useCatalogSeed({ accessToken: "test-token", pollIntervalMs: 1000 })
    );

    await act(async () => {
      await result.current.startSeed();
    });

    unmount();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });

    expect(getRecordSeedProgress).not.toHaveBeenCalled();
  });
});

//#endregion