/**
 * HOOK (USE CLINICIAN EDIT)
 * Description: Custom React hook managing form state, change detection, and submission for editing a clinician account.
 * Responsibility: Synchronizes name/email fields with the selected clinician, computes partial updates, calls updateClinician, and exposes update feedback.
 * Independence: Depends on authService for updates, errorMessage utilities for status mapping, and React state hooks.
 */

//#region Import

// React
import { useState } from "react";

// Services
import { updateClinician } from "../services/authService.js";

// Utilities
import { updateErrorMessage } from "../utils/clinicians/errorMessage.js";

//#endregion

//#region Hooks

/**
 * Manage state and submission logic for updating a selected clinician account.
 *
 * @param {object} params - Hook configuration parameters.
 * @param {string} params.accessToken - Administrator bearer access token.
 * @param {object} params.selected - Currently selected clinician record containing user_id, full_name, and email.
 * @param {Function} params.reload - Callback invoked to refresh the clinician list after saving changes.
 * @returns {object} Editable form state, save status, error/updated feedback, submit handler, and sync helper.
 */
export function useClinicianEdit({ accessToken, selected, reload }) {
  const [editName, setEditName] = useState("");
  const [editEmail, setEditEmail] = useState("");
  const [editPassword, setEditPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [updateError, setUpdateError] = useState("");
  const [updated, setUpdated] = useState(null);

  function syncWithClinician(clinician) {
    setEditName(clinician ? clinician.full_name : "");
    setEditEmail(clinician ? clinician.email : "");
    setEditPassword("");
    setUpdateError("");
    setUpdated(null);
  }

  async function handleUpdate(event) {
    event.preventDefault();
    setUpdateError("");
    setUpdated(null);

    // send only what changed
    const name = editName.trim();
    const changes = {};
    if (name !== selected.full_name) changes.fullName = name;
    if (editEmail !== selected.email) changes.email = editEmail;
    if (editPassword) changes.password = editPassword;
    if (Object.keys(changes).length === 0) {
      setUpdateError("Nothing to change.");
      return;
    }

    setSaving(true);
    try {
      await updateClinician(accessToken, selected.user_id, changes);
      // keep a new password on screen: it cannot be read again later
      setUpdated({ email: editEmail, password: changes.password ?? null });
      setEditName(name);
      setEditPassword("");
      reload();
    } catch (error) {
      setUpdateError(updateErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  return {
    name: editName,
    setName: setEditName,
    email: editEmail,
    setEmail: setEditEmail,
    password: editPassword,
    setPassword: setEditPassword,
    saving,
    error: updateError,
    updated,
    onSubmit: handleUpdate,
    syncWithClinician,
  };
}

//#endregion