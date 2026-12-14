import { useState } from "react";

import { createClinician } from "../../services/authService.js";
import { createErrorMessage } from "./errorMessage.js";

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