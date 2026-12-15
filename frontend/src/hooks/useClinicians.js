/**
 * HOOK (USE CLINICIANS)
 * Description: Composite React hook coordinating clinician list state, row selection, and create/edit/revoke/delete workflows.
 * Responsibility: Composes list, create, edit, revoke, and delete hooks and synchronizes selection state and feedback across operations.
 * Independence: Depends on sub-hooks within src/utils/clinicians/ without direct network or DOM logic.
 */

//#region Import

// Hooks
import { useClinicianCreate } from "./useClinicianCreate.js";
import { useClinicianDelete } from "./useClinicianDelete.js";
import { useClinicianEdit } from "./useClinicianEdit.js";
import { useClinicianRevoke } from "./useClinicianRevoke.js";
import { useCliniciansList } from "./useCliniciansList.js";

//#endregion

//#region Hooks

/**
 * Coordinate clinician list state, selection synchronization, and CRUD sub-hooks.
 *
 * @returns {object} List state, selection helpers, reload trigger, and sub-hook controllers (`create`, `edit`, `revoke`, `remove`).
 */
export function useClinicians() {
  const list = useCliniciansList();

  const create = useClinicianCreate({
    accessToken: list.accessToken,
    reload: list.reload,
  });

  const edit = useClinicianEdit({
    accessToken: list.accessToken,
    selected: list.selected,
    reload: list.reload,
  });

  const revoke = useClinicianRevoke({
    accessToken: list.accessToken,
    selected: list.selected,
    reload: list.reload,
  });

  const remove = useClinicianDelete({
    accessToken: list.accessToken,
    selected: list.selected,
    reload: list.reload,
    onAfterDelete: () => {
      list.setSelectedId(null);
      edit.syncWithClinician(null);
    },
  });

  // selecting a row also fills the edit form with that clinician's data
  function handleSelect(clinician) {
    list.setSelectedId(clinician.user_id);
    edit.syncWithClinician(clinician);
    revoke.resetFeedback();
    remove.resetFeedback();
  }

  return {
    clinicians: list.clinicians,
    loading: list.loading,
    loadError: list.loadError,
    selectedId: list.selectedId,
    selected: list.selected,
    canEdit: list.canEdit,
    canDelete: list.canDelete,
    reload: list.reload,
    handleSelect,
    create,
    edit,
    revoke,
    remove,
  };
}

//#endregion