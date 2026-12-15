/**
 * HOOK (USE CLINICIAN CREATE)
 * Description: Custom React hook managing form state, validation, and submission for creating a clinician account.
 * Responsibility: Handles name, email, and generated password inputs, calls createClinician, triggers list reload, and exposes one-time created credentials.
 * Independence: Depends on authService for creation, errorMessage utilities for status mapping, and React state hooks.
 */

//#region Import

// React
import { useState } from "react";

// Services
import { createClinician } from "../services/authService.js";

// Utilities
import { createErrorMessage } from "../utils/clinicians/errorMessage.js";

//#endregion

//#region Hooks

/**
 * Manage state and submission logic for creating a new clinician account.
 *
 * @param {object} params - Hook configuration parameters.
 * @param {string} params.accessToken - Administrator bearer access token.
 * @param {Function} params.reload - Callback invoked to refresh the clinician list after creation.
 * @returns {object} Controlled form state, submission status, error/created feedback, and submit handler.
 */
export function useClinicianCreate({ accessToken, reload }) {
  const [createName, setCreateName] = useState("");
  const [createEmail, setCreateEmail] = useState("");
  const [createPassword, setCreatePassword] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");
  const [created, setCreated] = useState(null);

  async function handleCreate(event) {
    event.preventDefault();
    setCreateError("");
    setCreated(null);
    if (!createPassword) {
      setCreateError("Generate a password first.");
      return;
    }
    setCreating(true);
    try {
      await createClinician(accessToken, {
        email: createEmail,
        fullName: createName,
        password: createPassword,
      });
      // keep the password on screen: it cannot be read again later
      setCreated({ email: createEmail, password: createPassword });
      setCreateName("");
      setCreateEmail("");
      setCreatePassword("");
      reload();
    } catch (error) {
      setCreateError(createErrorMessage(error));
    } finally {
      setCreating(false);
    }
  }

  return {
    name: createName,
    setName: setCreateName,
    email: createEmail,
    setEmail: setCreateEmail,
    password: createPassword,
    setPassword: setCreatePassword,
    creating,
    error: createError,
    created,
    onSubmit: handleCreate,
  };
}

//#endregion