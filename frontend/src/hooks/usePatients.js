/**
 * HOOK (USE PATIENTS)
 * Description: Composite React hook coordinating patient state and ingestion operation workflows.
 * Responsibility: Composes patient creation (and future list/selection/simulation sub-hooks) and exposes state and handlers to components.
 * Independence: Delegates domain requests and error mapping to sub-hooks without direct network or DOM logic.
 */

//#region Import

// Context
import { useAuth } from "../context/AuthContext.jsx";

// Hooks
import { usePatientCreate } from "./usePatientCreate.js";

//#endregion

//#region Hooks

/**
 * Coordinate patient ingestion state and sub-hook controllers.
 *
 * @returns {object} Patient state, selection placeholders, and sub-hook controller (`register`).
 */
export function usePatients() {
  const { token } = useAuth();
  const register = usePatientCreate({ accessToken: token });

  return {
    patients: [],
    loading: false,
    loadError: null,
    selectedId: null,
    selected: null,
    reload: () => {},
    handleSelect: () => {},
    register,
  };
}

//#endregion