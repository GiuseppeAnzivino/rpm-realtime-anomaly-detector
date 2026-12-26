"""TEST SUITE (UNIT TESTS)
    Description: Tests of the record and seed schemas.
    Responsibility: Verifies Pydantic validation, computed duration, and SeedProgress normalization.
    Independence: Pure unit tests; no database, ORM, or external services required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from dataclasses import replace
from types import SimpleNamespace

# Third party
import pytest
from pydantic import ValidationError

# Api layer
from api.schemas.records import (
    DatasetRecordResponse,
    SeedProgressResponse,
    SignalInfoResponse,
)

# Business layer
from business.services.catalog_seed_service import SeedProgress

# endregion

# region Fixtures


@pytest.fixture(name="progress_snapshot")
def fixture_progress_snapshot() -> SeedProgress:
    """Provide a SeedProgress snapshot without an explicit status attribute."""
    return SeedProgress(
        current_source="mitdb",
        processed=1,
        total=4,
        seeded_count=1,
        skipped_count=0,
        running=True,
        error=None,
    )


# endregion

# region Signal and Record Schema Tests


def test_signal_info_response_from_attributes():
    """Verify SignalInfoResponse validates attributes from a signal-like object."""
    signal = SimpleNamespace(code="MLII", unit="mV")

    response = SignalInfoResponse.model_validate(signal)

    assert response.code == "MLII"
    assert response.unit == "mV"


def test_signal_info_response_rejects_missing_fields():
    """Verify missing code or unit raises ValidationError."""
    with pytest.raises(ValidationError):
        SignalInfoResponse.model_validate(SimpleNamespace(code="MLII"))


def test_dataset_record_response_from_attributes_and_duration(record_100):
    """Verify DatasetRecordResponse maps fields, signals, and computed duration."""
    response = DatasetRecordResponse.model_validate(record_100)

    assert response.record == "100"
    assert response.dataset_source == "MIT-BIH Arrhythmia"
    assert response.title == "Record 100"
    assert response.description == "Two-lead ECG, 30 minutes"
    assert [(signal.code, signal.unit) for signal in response.signals] == [
        ("MLII", "mV"),
        ("V5", "mV"),
    ]
    assert response.sample_rate_hz == 360.0
    assert response.sample_count == 650000
    assert response.duration_seconds == pytest.approx(650000 / 360.0)
    assert response.annotations == "Beat annotations"


@pytest.mark.parametrize("sample_rate_hz", [0.0, -10.0])
def test_dataset_record_response_duration_zero_when_non_positive_rate(
    record_100,
    sample_rate_hz: float,
):
    """Verify duration_seconds returns 0.0 when sample_rate_hz is zero or negative."""
    record = replace(record_100, sample_rate_hz=sample_rate_hz)

    response = DatasetRecordResponse.model_validate(record)

    assert response.duration_seconds == 0.0


def test_dataset_record_response_rejects_missing_required_fields(record_100):
    """Verify incomplete record objects raise ValidationError."""
    incomplete = SimpleNamespace(record=record_100.record, dataset_source=record_100.dataset_source)

    with pytest.raises(ValidationError):
        DatasetRecordResponse.model_validate(incomplete)


# endregion

# region Seed Schema Tests


def test_seed_progress_response_defaults():
    """Verify SeedProgressResponse initializes with idle defaults."""
    response = SeedProgressResponse()

    assert response.status == "idle"
    assert response.current_source is None
    assert response.processed == 0
    assert response.total == 0
    assert response.seeded_count == 0
    assert response.skipped_count == 0
    assert response.error is None


def test_seed_progress_response_from_dict_preserves_status():
    """Verify dict input keeps explicit status without running/total derivation."""
    response = SeedProgressResponse.model_validate({"status": "completed", "total": 0})

    assert response.status == "completed"
    assert response.total == 0


def test_seed_progress_response_from_object_with_explicit_status():
    """Verify objects already exposing status are preserved by the pre-validator."""
    progress = SimpleNamespace(status="custom", running=True, processed=0, total=10)

    response = SeedProgressResponse.model_validate(progress)

    assert response.status == "custom"


def test_seed_progress_response_derives_running_status(progress_snapshot: SeedProgress):
    """Verify running=True takes precedence over error and completion thresholds."""
    progress = replace(progress_snapshot, running=True, error="transient warning", processed=4, total=4)

    response = SeedProgressResponse.model_validate(progress)

    assert response.status == "running"
    assert response.error == "transient warning"


def test_seed_progress_response_derives_failed_status(progress_snapshot: SeedProgress):
    """Verify non-running progress with an error maps to status='failed'."""
    progress = replace(progress_snapshot, running=False, error="seed failed")

    response = SeedProgressResponse.model_validate(progress)

    assert response.status == "failed"
    assert response.error == "seed failed"


def test_seed_progress_response_derives_completed_status(progress_snapshot: SeedProgress):
    """Verify finished progress with positive total and no error maps to 'completed'."""
    progress = replace(
        progress_snapshot,
        current_source=None,
        running=False,
        processed=4,
        total=4,
        error=None,
    )

    response = SeedProgressResponse.model_validate(progress)

    assert response.status == "completed"
    assert response.current_source is None


@pytest.mark.parametrize(
    ("processed", "total"),
    [
        (0, 0),
        (2, 4),
    ],
)
def test_seed_progress_response_derives_idle_status(
    progress_snapshot: SeedProgress,
    processed: int,
    total: int,
):
    """Verify non-running, error-free progress below completion maps to 'idle'."""
    progress = replace(progress_snapshot, running=False, error=None, processed=processed, total=total)

    response = SeedProgressResponse.model_validate(progress)

    assert response.status == "idle"


# endregion
