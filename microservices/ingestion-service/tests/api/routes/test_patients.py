"""TEST SUITE (UNIT TESTS)
    Description: Tests of the record schemas.
    Responsibility: Verifies the conversion of a dataset record into the response, including the duration.
    Independence: No database needed.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Dataclasses
import dataclasses

# Api layer
from api.schemas.records import DatasetRecordResponse

#endregion

#region Response Tests

def test_response_from_record(record_100):
    """Verify that the response copies the record data and computes the duration in seconds."""
    response = DatasetRecordResponse.from_record(record_100)

    assert response.record == "100"
    assert [(signal.code, signal.unit) for signal in response.signals] == [("MLII", "mV"), ("V5", "mV")]
    assert response.duration_seconds == 1805.6


def test_response_duration_is_zero_without_sample_rate(record_100):
    """Verify that a record with no sampling frequency has a duration of zero."""
    record = dataclasses.replace(record_100, sample_rate_hz=0.0)

    assert DatasetRecordResponse.from_record(record).duration_seconds == 0.0

#endregion