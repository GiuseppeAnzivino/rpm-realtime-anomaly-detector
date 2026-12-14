"""TEST CONFIGURATION (SHARED FIXTURES)
    Description: Fixtures shared by the Ingestion-Service tests.
    Responsibility: Provides isolated in-memory databases and factories of test data.
    Independence: SQLite in memory, no external services.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

# Data layer
from data.models import Base, Patient, PatientSignal
from data.repositories import PatientRepository

#endregion

#region Database Fixtures

@pytest.fixture(name="session")
def fixture_session():
    """Provide an isolated in-memory database session for each test."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


@pytest.fixture(name="foreign_key_session")
def fixture_foreign_key_session():
    """Provide a session on SQLite with foreign keys enforced, as PostgreSQL does.

        SQLite ignores foreign keys unless the pragma is enabled on every connection.
    """
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()

#endregion

#region Data Fixtures

@pytest.fixture(name="build_patient")
def fixture_build_patient():
    """Provide a factory of in-memory patients with their signals, not yet saved.

        Any column can be overridden by keyword, including with None.
    """

    def build(label="Patient 1", signals=("MLII", "V1"), **overrides):
        fields = {"label": label, "dataset_source": "mitdb", "source_record": "100", **overrides}
        patient = Patient(**fields)
        patient.signals = [PatientSignal(channel_code=code) for code in signals]
        return patient

    return build

#endregion

#region Repository Fixtures

@pytest.fixture(name="patient_repository")
def fixture_patient_repository(session):
    """Provide a patient repository backed by the test database."""
    return PatientRepository(session)

#endregion