"""TEST SUITE (UNIT TESTS)
    Description: Tests of the record and seed schemas.
    Responsibility: Verifies domain-to-schema conversions for dataset records, signals, duration, and seed progress.
    Independence: No database or external services needed.
"""

from __future__ import annotations

# region Import

# Standard library
from dataclasses import replace

# Third party
import pytest

# Api layer
from api.schemas.records import (
    DatasetRecordResponse,
    SeedProgressResponse,
    SignalInfoResponse,
)

# Business layer
from business.models import DatasetRecord, SignalInfo
from business.services.catalog_seed_service import SeedProgress

# endregion

# region Fixtures


@pytest.fixture(name="record_100")
def fixture_record_100():
    """Provide a sample DatasetRecord instance with two signals."""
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


@pytest.fixture(name="seed_progress")
def fixture_seed_progress() -> SeedProgress:
    """Provide a sample active SeedProgress snapshot."""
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


def test_signal_info_response_from_signal():
    """Ensure SignalInfoResponse copies signal code and unit."""
    signal = SignalInfo(code="MLII", unit="mV")

    response = SignalInfoResponse.from_signal(signal)

    assert response.code == "MLII"
    assert response.unit == "mV"


def test_response_from_record(record_100):
    """Ensure DatasetRecordResponse copies record fields, maps signals, and computes duration."""
    response = DatasetRecordResponse.from_record(record_100)

    assert response.record == "100"
    assert response.dataset_source == "MIT-BIH Arrhythmia"
    assert response.title == "MIT-BIH Arrhythmia record 100"
    assert response.description == "PhysioNet MIT-BIH Arrhythmia recording (100)."
    assert [(signal.code, signal.unit) for signal in response.signals] == [
        ("MLII", "mV"),
        ("V5", "mV"),
    ]
    assert response.sample_rate_hz == 360.0
    assert response.sample_count == 650016
    assert response.duration_seconds == pytest.approx(650016 / 360.0)
    assert response.annotations == "WFDB annotations (when available)"


def test_response_duration_is_zero_without_sample_rate(record_100):
    """Ensure duration_seconds is 0.0 when sample_rate_hz is non-positive."""
    zero_rate_record = replace(record_100, sample_rate_hz=0.0)
    negative_rate_record = replace(record_100, sample_rate_hz=-10.0)

    assert DatasetRecordResponse.from_record(zero_rate_record).duration_seconds == 0.0
    assert DatasetRecordResponse.from_record(negative_rate_record).duration_seconds == 0.0


# endregion

# region Seed Schema Tests


def test_seed_progress_response_from_progress_running(seed_progress: SeedProgress):
    """Ensure SeedProgressResponse maps active progress to status='running'."""
    response = SeedProgressResponse.from_progress(seed_progress)

    assert response.status == "running"
    assert response.current_source == "mitdb"
    assert response.processed == 1
    assert response.total == 4
    assert response.seeded_count == 1
    assert response.skipped_count == 0
    assert response.error is None


def test_seed_progress_response_from_progress_completed(seed_progress: SeedProgress):
    """Ensure SeedProgressResponse maps finished progress without errors to status='completed'."""
    completed_progress = replace(seed_progress, current_source=None, processed=4, running=False)

    response = SeedProgressResponse.from_progress(completed_progress)

    assert response.status == "completed"
    assert response.current_source is None
    assert response.processed == 4
    assert response.total == 4
    assert response.error is None


def test_seed_progress_response_from_progress_idle():
    """Ensure SeedProgressResponse maps non-running progress with total=0 to status='idle'."""
    idle_progress = SeedProgress(
        current_source=None,
        processed=0,
        total=0,
        seeded_count=0,
        skipped_count=0,
        running=False,
        error=None,
    )

    response = SeedProgressResponse.from_progress(idle_progress)

    assert response.status == "idle"
    assert response.error is None


def test_seed_progress_response_from_progress_error(seed_progress: SeedProgress):
    """Ensure SeedProgressResponse maps failed progress to status='error'."""
    failed_progress = replace(seed_progress, running=False, error="seed failed")

    response = SeedProgressResponse.from_progress(failed_progress)

    assert response.status == "failed"
    assert response.error == "seed failed"


def test_seed_progress_response_defaults():
    """Ensure SeedProgressResponse initializes with idle defaults."""
    response = SeedProgressResponse()

    assert response.status == "idle"
    assert response.current_source is None
    assert response.processed == 0
    assert response.total == 0
    assert response.seeded_count == 0
    assert response.skipped_count == 0
    assert response.error is None


# endregion