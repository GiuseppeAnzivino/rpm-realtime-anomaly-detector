"""DATA LAYER (MODELS PACKAGE)
    Description: Single access point to the models of the data layer.
    Responsibility: Imports every model, so that all tables are registered in the metadata before the schema is created.
    Independence: No dependency on the business or presentation layers.
"""

from data.models.base import Base
from data.models.patient import Patient
from data.models.patient_assignment import PatientAssignment
from data.models.patient_signal import PatientSignal
from data.models.record import DatasetCatalogRecord

__all__ = [
    "Base",
    "Patient",
    "PatientAssignment",
    "PatientSignal",
    "DatasetCatalogRecord",
]