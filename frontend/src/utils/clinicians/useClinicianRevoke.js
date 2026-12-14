import { useState } from "react";

import { revokeClinician } from "../../services/authService.js";
import { revokeErrorMessage } from "./errorMessage.js";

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