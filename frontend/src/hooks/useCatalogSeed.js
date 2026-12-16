/**
 * HOOK (CATALOG SEED)
 * Description: Manages background dataset catalog seeding state, progress polling, and completion callback.
 * Responsibility: Starts seeding via POST /api/ingestion/records/seed, polls GET /api/ingestion/records/seed while running, stops on terminal states or unmount, and notifies when completed.
 * Independence: Uses React hooks and ingestionService without coupling to specific page or card markup.
 */

//#region Import

import { useCallback, useEffect, useRef, useState } from "react";

// Services
import {
  getRecordSeedProgress,
  seedRecords,
} from "../services/ingestionService";

//#endregion

//#region Constants

const DEFAULT_POLL_INTERVAL_MS = 1000;

//#endregion

//#region Hook

/**
 * Manage catalog seeding trigger and progress polling for an authenticated session.
 *
 * @param {object} [options] - Hook configuration options.
 * @param {string | null} [options.accessToken] - Bearer access token for ingestion endpoints.
 * @param {number} [options.pollIntervalMs=1000] - Polling interval in milliseconds while running.
 * @param {(progress: object) => void | Promise<void>} [options.onCompleted] - Callback invoked once when seeding reaches "completed".
 * @returns {object} Seed state, handlers, and status flags.
 */
export function useCatalogSeed({
  accessToken = null,
  pollIntervalMs = DEFAULT_POLL_INTERVAL_MS,
  onCompleted,
} = {}) {
  const [progress, setProgress] = useState(null);
  const [isStarting, setIsStarting] = useState(false);
  const [isPolling, setIsPolling] = useState(false);
  const [error, setError] = useState(null);

  const timerRef = useRef(null);
  const mountedRef = useRef(true);
  const completedNotifiedRef = useRef(false);
  const onCompletedRef = useRef(onCompleted);

  useEffect(() => {
    onCompletedRef.current = onCompleted;
  }, [onCompleted]);

  const clearPollTimer = useCallback(() => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    if (mountedRef.current) {
      setIsPolling(false);
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (timerRef.current !== null) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
    };
  }, []);

  const scheduleNextPoll = useCallback(
    (token, delayMs) => {
      clearPollTimer();
      if (!mountedRef.current || !token) return;

      setIsPolling(true);
      timerRef.current = setTimeout(async () => {
        timerRef.current = null;
        if (!mountedRef.current) return;

        try {
          const snapshot = await getRecordSeedProgress(token);
          if (!mountedRef.current) return;

          setProgress(snapshot);
          setError(null);

          if (snapshot?.status === "running") {
            scheduleNextPoll(token, delayMs);
          } else {
            setIsPolling(false);
            if (
              snapshot?.status === "completed" &&
              !completedNotifiedRef.current
            ) {
              completedNotifiedRef.current = true;
              await onCompletedRef.current?.(snapshot);
            }
          }
        } catch (err) {
          if (!mountedRef.current) return;
          setIsPolling(false);
          setError(err?.message || "Failed to poll catalog seed progress");
        }
      }, delayMs);
    },
    [clearPollTimer]
  );

  const startSeed = useCallback(async () => {
    if (!accessToken) {
      setError("Missing authentication token");
      return null;
    }

    clearPollTimer();
    completedNotifiedRef.current = false;
    setError(null);
    setIsStarting(true);

    try {
      const initial = await seedRecords(accessToken);
      if (!mountedRef.current) return initial;

      setProgress(initial);

      if (initial?.status === "running") {
        scheduleNextPoll(accessToken, pollIntervalMs);
      } else if (
        initial?.status === "completed" &&
        !completedNotifiedRef.current
      ) {
        completedNotifiedRef.current = true;
        await onCompletedRef.current?.(initial);
      }

      return initial;
    } catch (err) {
      if (!mountedRef.current) return null;
      setError(err?.message || "Failed to start catalog seeding");
      return null;
    } finally {
      if (mountedRef.current) {
        setIsStarting(false);
      }
    }
  }, [accessToken, clearPollTimer, pollIntervalMs, scheduleNextPoll]);

  return {
    progress,
    isStarting,
    isPolling,
    error,
    startSeed,
    stopPolling: clearPollTimer,
  };
}

export default useCatalogSeed;

//#endregion