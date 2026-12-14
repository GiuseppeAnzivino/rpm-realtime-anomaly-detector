import { useState } from "react";

import { deleteClinician } from "../../services/authService.js";
import { deleteErrorMessage } from "./errorMessage.js";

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