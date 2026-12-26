"""TEST SUITE (RECORD ROUTES)
    Description: Unit test suite for dataset record and background seeding endpoints.
    Responsibility: Verifies GET /records listing and POST/GET /records/seed start and progress reporting.
    Independence: Exercises FastAPI routes with a mocked record service and test client, no network or DB.
"""

from __future__ import annotations

# region Import

# Standard library
from dataclasses import replace
from unittest.mock import Mock

# Third party
from fastapi.testclient import TestClient
import pytest

# Api layer
from api.dependencies import get_record_service

# Business layer
from business.models import DatasetRecord, SignalInfo
from business.services.catalog_seed_service import SeedProgress

# Main
from main import create_app

# endregion

# region Fixtures


@pytest.fixture(name="sample_record")
def fixture_sample_record() -> DatasetRecord:
    """Provide a sample domain dataset record."""
    return DatasetRecord(
        record="100",
        dataset_source="MIT-BIH Arrhythmia",
        title="MIT-BIH Arrhythmia record 100",
        description="PhysioNet MIT-BIH Arrhythmia recording (100).",
        signals=(
            SignalInfo(code="MLII", unit="mV"),
            SignalInfo(code="V5", unit="mV"),
        ),
        sample_rate_hz=360.0,
        sample_count=650016,
        annotations="WFDB annotations (when available)",
    )


@pytest.fixture(name="record_service")
def fixture_record_service(sample_record: DatasetRecord) -> Mock:
    """Provide a mocked RecordService."""
    service = Mock()
    service.list_records.return_value = (sample_record,)
    service.start_seed.return_value = SeedProgress(
        current_source="mitdb",
        processed=0,
        total=2,
        seeded_count=0,
        skipped_count=0,
        running=True,
        error=None,
    )
    service.get_seed_status.return_value = SeedProgress(
        current_source=None,
        processed=2,
        total=2,
        seeded_count=2,
        skipped_count=0,
        running=False,
        error=None,
    )
    return service


@pytest.fixture(name="client")
def fixture_client(record_service: Mock) -> TestClient:
    """Provide a TestClient with get_record_service overridden."""
    app = create_app()
    app.dependency_overrides[get_record_service] = lambda: record_service
    return TestClient(app)


# endregion

# region List Tests


def test_list_records_returns_catalog_records(client: TestClient, record_service: Mock):
    """Verify GET /records returns serialized catalog records."""
    response = client.get("/api/ingestion/records")

    assert response.status_code == 200
    body = response.json()
    assert [item["record"] for item in body] == ["100"]
    assert body[0]["signals"] == [
        {"code": "MLII", "unit": "mV"},
        {"code": "V5", "unit": "mV"},
    ]
    assert body[0]["sample_rate_hz"] == 360.0
    assert body[0]["sample_count"] == 650016
    assert body[0]["duration_seconds"] == pytest.approx(650016 / 360.0)
    record_service.list_records.assert_called_once_with()


def test_list_records_computes_zero_duration_when_rate_non_positive(
    client: TestClient,
    record_service: Mock,
    sample_record: DatasetRecord,
):
    """Verify duration_seconds is 0.0 when sample_rate_hz is zero or negative."""
    record_service.list_records.return_value = (replace(sample_record, sample_rate_hz=0.0),)

    response = client.get("/api/ingestion/records")

    assert response.status_code == 200
    assert response.json()[0]["duration_seconds"] == 0.0


def test_list_records_returns_empty_list_when_catalog_is_empty(
    client: TestClient,
    record_service: Mock,
):
    """Verify GET /records returns an empty list when no records exist."""
    record_service.list_records.return_value = ()

    response = client.get("/api/ingestion/records")

    assert response.status_code == 200
    assert response.json() == []


# endregion

# region Seed Tests


def test_start_seed_triggers_service_and_returns_progress(
    client: TestClient,
    record_service: Mock,
):
    """Verify POST /records/seed starts seeding and returns the progress snapshot."""
    response = client.post("/api/ingestion/records/seed")

    assert response.status_code == 200
    record_service.start_seed.assert_called_once_with()
    assert response.json() == {
        "status": "running",
        "current_source": "mitdb",
        "processed": 0,
        "total": 2,
        "seeded_count": 0,
        "skipped_count": 0,
        "error": None,
    }


def test_get_seed_status_returns_current_progress(client: TestClient, record_service: Mock):
    """Verify GET /records/seed returns the current seeding progress snapshot."""
    response = client.get("/api/ingestion/records/seed")

    assert response.status_code == 200
    record_service.get_seed_status.assert_called_once_with()
    assert response.json() == {
        "status": "completed",
        "current_source": None,
        "processed": 2,
        "total": 2,
        "seeded_count": 2,
        "skipped_count": 0,
        "error": None,
    }


def test_get_seed_status_returns_failed_when_error_present(
    client: TestClient,
    record_service: Mock,
):
    """Verify GET /records/seed maps a non-running snapshot with error to failed."""
    record_service.get_seed_status.return_value = SeedProgress(
        current_source="mitdb",
        processed=1,
        total=2,
        seeded_count=0,
        skipped_count=1,
        running=False,
        error="boom",
    )

    response = client.get("/api/ingestion/records/seed")

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert response.json()["error"] == "boom"


def test_route_propagates_service_exception_when_strict(record_service: Mock):
    """Verify exceptions raised by RecordService bubble up when server exceptions are raised."""
    record_service.list_records.side_effect = RuntimeError("catalog failure")
    app = create_app()
    app.dependency_overrides[get_record_service] = lambda: record_service
    strict_client = TestClient(app, raise_server_exceptions=True)

    with pytest.raises(RuntimeError, match="catalog failure"):
        strict_client.get("/api/ingestion/records")


# endregion
