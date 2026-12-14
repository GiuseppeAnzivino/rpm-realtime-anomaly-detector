import { useState } from "react";

import { updateClinician } from "../../services/authService.js";
import { updateErrorMessage } from "./errorMessage.js";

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