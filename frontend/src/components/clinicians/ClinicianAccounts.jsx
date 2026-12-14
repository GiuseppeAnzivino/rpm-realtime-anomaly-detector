/**
 * Contenuto della sezione "Clinician Management": a sinistra la tabella dei clinician
 * (scorrevole in verticale), a destra una scheda con il form di ogni operazione.
 * Tutte le operazioni sono collegate al backend: lista, creazione, modifica,
 * revoca, periodo di retention e purge.
 */

import { useClinicians } from "../../utils/clinicians/useClinicians.js";
import ClinicianTable from "./ClinicianTable.jsx";
import CreateClinicianCard from "./CreateClinicianCard.jsx";
import DeleteClinicianCard from "./DeleteClinicianCard.jsx";
import EditClinicianCard from "./EditClinicianCard.jsx";
import RevokeClinicianCard from "./RevokeClinicianCard.jsx";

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