"""TEST SUITE (UNIT TESTS)
    Description: Tests of the api.schemas package.
    Responsibility: Verifies the public names and that the re-exported classes are the ones defined in the modules.
    Independence: No database needed.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Api layer
import api.schemas as package
from api.schemas import assignment, ingestion, patients, records

# endregion

# region Package Tests

def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported schemas."""
    assert sorted(package.__all__) == [
        "AssignClinicianRequest",
        "BufferStatusResponse",
        "ClinicianAssignmentListResponse",
        "CreatePatientRequest",
        "DatasetRecordResponse",
        "IngestionStartRequest",
        "PatientAssignmentListResponse",
        "PatientAssignmentResponse",
        "PatientResponse",
        "ReplayStatusResponse",
        "SeedProgressResponse",
        "SignalInfoResponse",
        "StreamWindowMessage",
    ]


def test_exports_are_the_module_classes():
    """Verify that the re-exported classes are the ones defined in the modules."""
    assert package.AssignClinicianRequest is assignment.AssignClinicianRequest
    assert (
        package.ClinicianAssignmentListResponse
        is assignment.ClinicianAssignmentListResponse
    )
    assert (
        package.PatientAssignmentListResponse
        is assignment.PatientAssignmentListResponse
    )
    assert package.PatientAssignmentResponse is assignment.PatientAssignmentResponse
    assert package.CreatePatientRequest is patients.CreatePatientRequest
    assert package.PatientResponse is patients.PatientResponse
    assert package.DatasetRecordResponse is records.DatasetRecordResponse
    assert package.SeedProgressResponse is records.SeedProgressResponse
    assert package.SignalInfoResponse is records.SignalInfoResponse
    assert package.BufferStatusResponse is ingestion.BufferStatusResponse
    assert package.IngestionStartRequest is ingestion.IngestionStartRequest
    assert package.ReplayStatusResponse is ingestion.ReplayStatusResponse
    assert package.StreamWindowMessage is ingestion.StreamWindowMessage


# endregion
