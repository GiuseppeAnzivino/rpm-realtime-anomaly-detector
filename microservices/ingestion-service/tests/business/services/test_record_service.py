"""TESTS (RECORD SERVICE)
    Description: Unit test suite for record lookups and background catalog seeding with progress tracking.
    Responsibility: Verifies catalog delegation, seed lifecycle, progress updates, error capture and restarts.
    Independence: Exercises RecordService with a mocked catalog and fake seed callables, no real downloads.
"""

from __future__ import annotations

#region Import

# Standard library
import threading
from dataclasses import FrozenInstanceError
from unittest.mock import Mock

# Third party
import pytest

# Business layer
from business.services.record_service import RecordService, SeedProgress

#endregion

#region Fixtures

@pytest.fixture(name="catalog")
def fixture_catalog():
    """Provide a mocked dataset catalog."""
    return Mock()


@pytest.fixture(name="gate")
def fixture_gate():
    """Provide an event that holds a fake seed until the test releases it."""
    event = threading.Event()
    yield event
    event.set()  # never leave a seed thread blocked after the test


@pytest.fixture(name="blocking_seed")
def fixture_blocking_seed(gate):
    """Provide a fake seed that blocks on the gate and then returns zero."""
    def seed(on_progress):
        gate.wait(5)
        return 0

    return Mock(side_effect=seed)


@pytest.fixture(name="join_seed")
def fixture_join_seed():
    """Provide a function waiting for every running seed thread to finish."""
    def join(timeout=5.0):
        for thread in threading.enumerate():
            if thread.name == "record-catalog-seed":
                thread.join(timeout)

    return join

#endregion

#region Record Lookup Tests

def test_list_records_delegates_to_the_catalog(catalog):
    """Ensure the available records come straight from the catalog."""
    records = (object(), object())
    catalog.list_records.return_value = records

    assert RecordService(catalog).list_records() == records
    catalog.list_records.assert_called_once_with()


def test_get_record_delegates_to_the_catalog(catalog):
    """Ensure a single record is requested from the catalog by its identifier."""
    record = object()
    catalog.get_record.return_value = record

    assert RecordService(catalog).get_record("rec1") is record
    catalog.get_record.assert_called_once_with("rec1")


def test_get_record_propagates_catalog_errors(catalog):
    """Ensure catalog errors reach the caller unchanged."""
    catalog.get_record.side_effect = RuntimeError("unreadable")

    with pytest.raises(RuntimeError, match="unreadable"):
        RecordService(catalog).get_record("rec1")

#endregion

#region Seed Progress Snapshot Tests

def test_initial_seed_status_is_idle(catalog):
    """Ensure a new service reports an idle seed with empty counters."""
    assert RecordService(catalog).get_seed_status() == SeedProgress()


def test_seed_progress_to_dict_exposes_every_field():
    """Ensure the snapshot serializes all fields for the API response."""
    snapshot = SeedProgress(status="running", processed=2, total=5)

    assert snapshot.to_dict() == {
        "status": "running",
        "current_source": None,
        "processed": 2,
        "total": 5,
        "seeded_count": 0,
        "skipped_count": 0,
        "error": None,
    }


def test_seed_progress_snapshot_is_immutable():
    """Ensure a snapshot cannot be modified after it is handed out."""
    snapshot = SeedProgress()

    with pytest.raises(FrozenInstanceError):
        snapshot.status = "running"

#endregion

#region Seed Start Tests

def test_start_seed_without_seed_function_reports_an_error(catalog):
    """Ensure starting without a configured seed function reports an error status."""
    service = RecordService(catalog)

    snapshot = service.start_seed()

    assert snapshot.status == "error"
    assert snapshot.error == "Seed operation is not configured."
    assert service.get_seed_status() == snapshot


def test_start_seed_returns_a_running_snapshot_immediately(catalog, gate, blocking_seed, join_seed):
    """Ensure start returns right away with a running status while the seed is still busy."""
    service = RecordService(catalog, blocking_seed)

    snapshot = service.start_seed()

    assert snapshot == SeedProgress(status="running")
    gate.set()
    join_seed()


def test_start_seed_while_running_does_not_start_a_second_run(catalog, gate, blocking_seed, join_seed):
    """Ensure a second start during a run returns the current status without a new run."""
    service = RecordService(catalog, blocking_seed)

    first = service.start_seed()
    second = service.start_seed()
    gate.set()
    join_seed()

    assert first.status == "running"
    assert second.status == "running"
    assert blocking_seed.call_count == 1


def test_seed_is_called_with_a_progress_callback(catalog, join_seed):
    """Ensure the seed function receives the progress callback as a keyword argument."""
    seed = Mock(return_value=0)

    RecordService(catalog, seed).start_seed()
    join_seed()

    seed.assert_called_once()
    assert callable(seed.call_args.kwargs["on_progress"])

#endregion

#region Progress Update Tests

def test_progress_reported_by_the_seed_is_visible_while_running(catalog, gate, join_seed):
    """Ensure counters reported during the run are exposed by the running status."""
    reported = threading.Event()

    def seed(on_progress):
        on_progress(current_source="rec1", processed=1, total=3, seeded_count=1, skipped_count=0)
        reported.set()
        gate.wait(5)
        return 1

    service = RecordService(catalog, seed)
    service.start_seed()

    assert reported.wait(5)
    assert service.get_seed_status() == SeedProgress(
        status="running",
        current_source="rec1",
        processed=1,
        total=3,
        seeded_count=1,
        skipped_count=0,
    )
    gate.set()
    join_seed()


def test_partial_progress_keeps_the_previous_values(catalog, gate, join_seed):
    """Ensure omitted counters keep the value of the previous report."""
    reported = threading.Event()

    def seed(on_progress):
        on_progress(current_source="rec1", processed=1, total=3, seeded_count=1)
        on_progress(processed=2)
        reported.set()
        gate.wait(5)
        return 2

    service = RecordService(catalog, seed)
    service.start_seed()

    assert reported.wait(5)
    status = service.get_seed_status()
    assert (status.current_source, status.processed, status.total, status.seeded_count) == ("rec1", 2, 3, 1)
    gate.set()
    join_seed()


def test_progress_values_of_the_wrong_type_are_ignored(catalog, gate, join_seed):
    """Ensure values with an unexpected type do not alter the progress."""
    reported = threading.Event()

    def seed(on_progress):
        on_progress(current_source=7, processed="x", total=3.5, seeded_count=None, skipped_count=[])
        reported.set()
        gate.wait(5)
        return 0

    service = RecordService(catalog, seed)
    service.start_seed()

    assert reported.wait(5)
    assert service.get_seed_status() == SeedProgress(status="running")
    gate.set()
    join_seed()


def test_a_snapshot_already_handed_out_is_not_changed_by_later_progress(catalog, gate, join_seed):
    """Ensure a snapshot taken before a progress update keeps its original values."""
    def seed(on_progress):
        gate.wait(5)
        on_progress(processed=4, total=4)
        return 4

    service = RecordService(catalog, seed)
    before = service.start_seed()
    gate.set()
    join_seed()

    assert before.processed == 0
    assert service.get_seed_status().processed == 4

#endregion

#region Seed Completion Tests

def test_completed_seed_reports_final_counters(catalog, join_seed):
    """Ensure a finished run reports the returned count and aligned totals."""
    def seed(on_progress):
        on_progress(current_source="rec9", processed=6, total=7, skipped_count=2)
        return 5

    service = RecordService(catalog, seed)
    service.start_seed()
    join_seed()

    assert service.get_seed_status() == SeedProgress(
        status="completed",
        current_source=None,
        processed=7,
        total=7,
        seeded_count=5,
        skipped_count=2,
        error=None,
    )


def test_completed_seed_keeps_the_reported_count_when_nothing_is_returned(catalog, join_seed):
    """Ensure the last reported seeded count is used when the seed returns no integer."""
    def seed(on_progress):
        on_progress(seeded_count=3, processed=3, total=3)

    service = RecordService(catalog, seed)
    service.start_seed()
    join_seed()

    status = service.get_seed_status()
    assert status.status == "completed"
    assert status.seeded_count == 3


def test_seed_can_be_started_again_after_completion(catalog, join_seed):
    """Ensure a finished run does not prevent a new one."""
    seed = Mock(return_value=1)
    service = RecordService(catalog, seed)

    service.start_seed()
    join_seed()
    service.start_seed()
    join_seed()

    assert seed.call_count == 2
    assert service.get_seed_status().status == "completed"

#endregion

#region Seed Error Tests

def test_failed_seed_reports_the_error_and_keeps_the_progress(catalog, join_seed):
    """Ensure a failure is captured in the status together with the last progress."""
    def seed(on_progress):
        on_progress(current_source="rec2", processed=1, total=3, seeded_count=1)
        raise RuntimeError("download failed")

    service = RecordService(catalog, seed)
    service.start_seed()
    join_seed()

    assert service.get_seed_status() == SeedProgress(
        status="error",
        current_source="rec2",
        processed=1,
        total=3,
        seeded_count=1,
        error="download failed",
    )


def test_seed_can_be_started_again_after_an_error(catalog, join_seed):
    """Ensure a failed run can be retried and the error is cleared on success."""
    seed = Mock(side_effect=[RuntimeError("boom"), 2])
    service = RecordService(catalog, seed)

    service.start_seed()
    join_seed()
    assert service.get_seed_status().status == "error"

    service.start_seed()
    join_seed()

    status = service.get_seed_status()
    assert status.status == "completed"
    assert status.seeded_count == 2
    assert status.error is None


def test_seed_without_progress_parameter_fails_instead_of_running_twice(catalog, join_seed):
    """Ensure a seed that cannot take the callback reports an error and is never run silently."""
    calls = []

    def seed():
        calls.append(1)
        return 1

    service = RecordService(catalog, seed)
    service.start_seed()
    join_seed()

    status = service.get_seed_status()
    assert status.status == "error"
    assert "on_progress" in status.error
    assert calls == []

#endregion