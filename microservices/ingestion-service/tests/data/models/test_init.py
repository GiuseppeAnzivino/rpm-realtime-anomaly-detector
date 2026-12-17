"""TEST SUITE (UNIT TESTS)
    Description: Tests of the public interface of the data models package.
    Responsibility: Verifies that the package exports exactly the models and that each one is the very class defined in its module.
    Independence: No database needed, only the classes are compared.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Data layer
import data.models as models
from data.models import base, patient, patient_assignment, patient_signal, record

#endregion

#region Package Export Tests

def test_package_exports_exactly_the_models():
    """Verify that the public interface lists every model and nothing else."""
    assert set(models.__all__) == {
        "Base",
        "Patient",
        "PatientAssignment",
        "PatientSignal",
        "DatasetCatalogRecord",
    }


def test_base_is_reexported():
    """Verify that the package exposes the very base class defined in base."""
    assert models.Base is base.Base


def test_patient_is_reexported():
    """Verify that the package exposes the very class defined in patient."""
    assert models.Patient is patient.Patient


def test_patient_assignment_is_reexported():
    """Verify that the package exposes the very class defined in patient_assignment."""
    assert models.PatientAssignment is patient_assignment.PatientAssignment


def test_patient_signal_is_reexported():
    """Verify that the package exposes the very class defined in patient_signal."""
    assert models.PatientSignal is patient_signal.PatientSignal


def test_catalog_record_is_reexported():
    """Verify that the package exposes the very class defined in record."""
    assert models.DatasetCatalogRecord is record.DatasetCatalogRecord

#endregion