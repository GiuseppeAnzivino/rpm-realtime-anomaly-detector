/**
 * HOOK (USE CLINICIAN DELETE)
 * Description: Custom React hook managing confirmation state and execution for permanently deleting a revoked clinician account.
 * Responsibility: Handles delete confirmation flow, calls deleteClinician, clears selection/form via callback, triggers list reload, and tracks deletion feedback.
 * Independence: Depends on authService for deletion, errorMessage utilities for status mapping, and React state hooks.
 */

//#region Import

// React
import { useState } from "react";

// Services
import { deleteClinician } from "../services/authService.js";

// Utilities
import { deleteErrorMessage } from "../utils/clinicians/errorMessage.js";

//#endregion

//#region Hooks

/**
 * Manage confirmation and deletion workflow for a selected clinician account.
 *
 * @param {object} params - Hook configuration parameters.
 * @param {string} params.accessToken - Administrator bearer access token.
 * @param {object} params.selected - Currently selected clinician record containing user_id and full_name.
 * @param {Function} params.reload - Callback invoked to refresh the clinician list after deletion.
 * @param {Function} [params.onAfterDelete] - Optional callback invoked after successful deletion to reset selection and dependent forms.
 * @returns {object} Confirmation state, loading/error/deleted feedback, and action handlers.
 */
export function useClinicianDelete({ accessToken, selected, reload, onAfterDelete }) {
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const [deletedName, setDeletedName] = useState("");

  function resetFeedback() {
    setConfirmDelete(false);
    setDeleteError("");
    setDeletedName("");
  }

  function askDeleteConfirmation(event) {
    event.preventDefault();
    setDeleteError("");
    setDeletedName("");
    setConfirmDelete(true);
  }

  async function handleDelete() {
    const { user_id: userId, full_name: name } = selected;
    setDeleting(true);
    try {
      await deleteClinician(accessToken, userId);
      setDeletedName(name);
      // the deleted account no longer exists: clear the selection and the edit form
      onAfterDelete?.();
      reload();
    } catch (error) {
      setDeleteError(deleteErrorMessage(error));
    } finally {
      setConfirmDelete(false);
      setDeleting(false);
    }
  }

  return {
    confirm: confirmDelete,
    setConfirm: setConfirmDelete,
    deleting,
    error: deleteError,
    deletedName,
    onAskConfirm: askDeleteConfirmation,
    onConfirm: handleDelete,
    resetFeedback,
  };
}

//#endregion