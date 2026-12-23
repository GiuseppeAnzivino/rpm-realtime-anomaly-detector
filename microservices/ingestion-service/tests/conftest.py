"""TEST CONFIGURATION (SHARED FIXTURES)
    Description: Fixtures shared by the Ingestion-Service tests.
    Responsibility: Provides isolated in-memory databases, factories of test data, a fake dataset catalog and API test clients.
    Independence: SQLite in memory, no external services.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
import uuid

# Third party
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Business layer
from business.models import DatasetRecord, SignalInfo
from business.services import CatalogSeedService

# Data layer
from data.models import Base, DatasetCatalogRecord, Patient, PatientSignal
from data.repositories import (
    CatalogRepository,
    PatientAssignmentRepository,
    PatientRepository,
)

# Integration layer
from integration.models import DEFAULT_SOURCES
from integration.physionet_client import PhysioNetClient

# Application exceptions
from exceptions import DatasetRecordNotFoundError, DatasetUnreadableError

# Main
from main import create_app

# endregion

# region Database Fixtures


@pytest.fixture(name="session")
def fixture_session():
    """Provide an isolated in-memory database session for each test."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db:
            yield db
    finally:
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
    try:
        with Session(engine) as db:
            yield db
    finally:
        engine.dispose()


# endregion

# region Data Fixtures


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


# endregion

# region Repository Fixtures


@pytest.fixture(name="patient_repository")
def fixture_patient_repository(session):
    """Provide a patient repository backed by the test database."""
    return PatientRepository(session)


@pytest.fixture(name="patient_assignment_repository")
def fixture_patient_assignment_repository(session):
    """Provide a patient assignment repository backed by the test database."""
    return PatientAssignmentRepository(session)


@pytest.fixture(name="catalog_repository")
def fixture_catalog_repository(session):
    """Provide a catalog repository backed by the test database."""
    return CatalogRepository(session)


# endregion

# region Service Fixtures


@pytest.fixture(name="sample_patient_id")
def fixture_sample_patient_id(session, build_patient) -> uuid.UUID:
    """Persist and return a sample patient identifier."""
    patient = build_patient()
    session.add(patient)
    session.commit()
    return patient.patient_id


# endregion

# region Catalog Fakes


class FakeDatasetCatalog:
    """In-memory dataset catalog that satisfies the DatasetCatalog protocol.

    Records listed in unreadable are known but their file cannot be read.
    """

    def __init__(self, records=(), unreadable=()):
        """Initialize the catalog.

        Args:
            records: Records the catalog knows.
            unreadable: Identifiers of records whose file cannot be read.
        """
        self._records = {item.record: item for item in records}
        self._unreadable = set(unreadable)

    def list_records(self):
        """Return every known record."""
        return tuple(self._records.values())

    def get_record(self, record):
        """Return one record.

        Args:
            record: Record identifier.

        Returns:
            The record metadata.

        Raises:
            DatasetUnreadableError: If the record is marked as unreadable.
            DatasetRecordNotFoundError: If the record is unknown.
        """
        if record in self._unreadable:
            raise DatasetUnreadableError(f"Record {record} is unreadable")
        if record not in self._records:
            raise DatasetRecordNotFoundError(f"Record {record} not found")
        return self._records[record]


# endregion

# region Catalog Fixtures


@pytest.fixture(name="record_100")
def fixture_record_100():
    """Provide the metadata of the MIT-BIH record 100."""
    return DatasetRecord(
        record="100",
        dataset_source="MIT-BIH Arrhythmia",
        title="Record 100",
        description="Two-lead ECG, 30 minutes",
        signals=(SignalInfo("MLII", "mV"), SignalInfo("V5", "mV")),
        sample_rate_hz=360.0,
        sample_count=650000,
        annotations="Beat annotations",
    )


@pytest.fixture(name="catalog")
def fixture_catalog(record_100):
    """Provide a fake catalog with record 100 and an unreadable record named broken."""
    return FakeDatasetCatalog(records=(record_100,), unreadable=("broken",))


# endregion

# region API Fixtures


@pytest.fixture(name="api_session_factory")
def fixture_api_session_factory():
    """Provide a session factory on an in-memory database usable from any thread.

    The routes run in a worker thread, so SQLite must share one connection between threads.
    """
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture(name="physionet_client")
def fixture_physionet_client():
    """Provide a PhysioNetClient configured with default sources for tests."""
    return PhysioNetClient(sources=DEFAULT_SOURCES)


@pytest.fixture(name="seed_service")
def fixture_seed_service(api_session_factory, physionet_client):
    """Provide a CatalogSeedService backed by the shared API SQLite session factory."""
    return CatalogSeedService(
        session_factory=api_session_factory,
        client=physionet_client,
        sources=DEFAULT_SOURCES,
    )


@pytest.fixture(name="client")
def fixture_client(api_session_factory, seed_service, physionet_client):
    """Provide a test client pre-populated with MIT-BIH record 100 in the catalog."""
    with api_session_factory() as db:
        db.add(
            DatasetCatalogRecord(
                dataset_code="mitdb",
                dataset_name="MIT-BIH Arrhythmia",
                record_id="100",
                sample_rate_hz=360.0,
                sample_count=650000,
                signals=[
                    {"code": "MLII", "unit": "mV"},
                    {"code": "V5", "unit": "mV"},
                ],
            )
        )
        db.commit()

    return TestClient(
        create_app(
            session_factory=api_session_factory,
            seed_service=seed_service,
            physionet_client=physionet_client,
        )
    )


@pytest.fixture(name="empty_client")
def fixture_empty_client(api_session_factory, physionet_client):
    """Provide a test client with an empty catalog and no background seed service."""
    return TestClient(
        create_app(
            session_factory=api_session_factory,
            physionet_client=physionet_client,
        )
    )


# endregion