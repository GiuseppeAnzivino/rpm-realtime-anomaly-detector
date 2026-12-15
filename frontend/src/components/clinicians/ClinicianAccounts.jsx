/**
 * COMPONENT (CLINICIAN ACCOUNTS)
 * Description: Clinician management section showing the clinician table and operation cards.
 * Responsibility: Connects clinician state from the useClinicians hook to the table and create, edit, revoke, and delete cards.
 * Independence: Delegates state management and backend calls to useClinicians and renders child cards without direct API calls.
 */

//#region Import

// Hooks
import { useClinicians } from "../../utils/clinicians/useClinicians.js";

// Components
import ClinicianTable from "./ClinicianTable.jsx";
import CreateClinicianCard from "./CreateClinicianCard.jsx";
import DeleteClinicianCard from "./DeleteClinicianCard.jsx";
import EditClinicianCard from "./EditClinicianCard.jsx";
import RevokeClinicianCard from "./RevokeClinicianCard.jsx";

//#endregion

//#region Components

/**
 * Render the clinician management layout with a selection table and operation cards.
 *
 * @returns {import("react").JSX.Element} The clinician accounts management view.
 */
export default function ClinicianAccounts() {
  const {
    clinicians,
    loading,
    loadError,
    selectedId,
    selected,
    canEdit,
    canDelete,
    reload,
    handleSelect,
    create,
    edit,
    revoke,
    remove,
  } = useClinicians();

  return (
    <div className="accounts-layout">
      <ClinicianTable
        clinicians={clinicians}
        loading={loading}
        loadError={loadError}
        selectedId={selectedId}
        onSelect={handleSelect}
        onRetry={reload}
      />

      <div className="ops-grid">
        <CreateClinicianCard
          name={create.name}
          setName={create.setName}
          email={create.email}
          setEmail={create.setEmail}
          password={create.password}
          setPassword={create.setPassword}
          creating={create.creating}
          error={create.error}
          created={create.created}
          onSubmit={create.onSubmit}
        />

        <EditClinicianCard
          selected={selected}
          canEdit={canEdit}
          name={edit.name}
          setName={edit.setName}
          email={edit.email}
          setEmail={edit.setEmail}
          password={edit.password}
          setPassword={edit.setPassword}
          saving={edit.saving}
          error={edit.error}
          updated={edit.updated}
          onSubmit={edit.onSubmit}
        />

        <RevokeClinicianCard
          selected={selected}
          canEdit={canEdit}
          confirm={revoke.confirm}
          setConfirm={revoke.setConfirm}
          revoking={revoke.revoking}
          error={revoke.error}
          revokedName={revoke.revokedName}
          onAskConfirm={revoke.onAskConfirm}
          onConfirm={revoke.onConfirm}
        />

        <DeleteClinicianCard
          selected={selected}
          canDelete={canDelete}
          confirm={remove.confirm}
          setConfirm={remove.setConfirm}
          deleting={remove.deleting}
          error={remove.error}
          deletedName={remove.deletedName}
          onAskConfirm={remove.onAskConfirm}
          onConfirm={remove.onConfirm}
        />
      </div>
    </div>
  );
}

//#endregion