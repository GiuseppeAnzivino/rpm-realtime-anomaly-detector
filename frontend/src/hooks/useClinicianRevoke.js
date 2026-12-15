/**
 * HOOK (USE CLINICIAN REVOKE)
 * Description: Custom React hook managing confirmation state and execution for revoking a clinician account.
 * Responsibility: Handles revoke confirmation flow, calls revokeClinician, triggers list reload, and tracks revocation feedback.
 * Independence: Depends on authService for revocation, errorMessage utilities for status mapping, and React state hooks.
 */

//#region Import

// React
import { useState } from "react";

// Services
import { revokeClinician } from "../services/authService.js";

// Utilities
import { revokeErrorMessage } from "../utils/clinicians/errorMessage.js";

//#endregion

//#region Hooks

/**
 * Manage confirmation and revocation workflow for a selected clinician account.
 *
 * @param {object} params - Hook configuration parameters.
 * @param {string} params.accessToken - Administrator bearer access token.
 * @param {object} params.selected - Currently selected clinician record containing user_id and full_name.
 * @param {Function} params.reload - Callback invoked to refresh the clinician list after revocation.
 * @returns {object} Confirmation state, loading/error/revoked feedback, and action handlers.
 */
export function useClinicianRevoke({ accessToken, selected, reload }) {
  const [confirmRevoke, setConfirmRevoke] = useState(false);
  const [revoking, setRevoking] = useState(false);
  const [revokeError, setRevokeError] = useState("");
  const [revokedName, setRevokedName] = useState("");

  function resetFeedback() {
    setConfirmRevoke(false);
    setRevokeError("");
    setRevokedName("");
  }

  function askRevokeConfirmation(event) {
    event.preventDefault();
    setRevokeError("");
    setRevokedName("");
    setConfirmRevoke(true);
  }

  async function handleRevoke() {
    const { user_id: userId, full_name: name } = selected;
    setRevoking(true);
    try {
      await revokeClinician(accessToken, userId);
      setRevokedName(name);
      reload();
    } catch (error) {
      setRevokeError(revokeErrorMessage(error));
    } finally {
      setConfirmRevoke(false);
      setRevoking(false);
    }
  }

  return {
    confirm: confirmRevoke,
    setConfirm: setConfirmRevoke,
    revoking,
    error: revokeError,
    revokedName,
    onAskConfirm: askRevokeConfirmation,
    onConfirm: handleRevoke,
    resetFeedback,
  };
}

//#endregion