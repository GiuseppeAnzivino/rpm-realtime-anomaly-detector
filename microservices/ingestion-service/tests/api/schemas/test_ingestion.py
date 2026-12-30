"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for ingestion Pydantic request and response schemas.
    Responsibility: Verifies default values, field validation constraints (ge/gt/optional),
    from_attributes serialization for BufferStatusResponse and ReplayStatusResponse,
    and StreamWindowMessage.from_domain conversion for numpy arrays and nested lists.
    Independence: Pure Pydantic/stdlib/numpy unit tests; no DB, broker, or service coupling.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from types import SimpleNamespace
import uuid

# Third party
import numpy as np
from pydantic import ValidationError
import pytest

# API schemas
from api.schemas import (
    BufferStatusResponse,
    IngestionStartRequest,
    ReplayStatusResponse,
    StreamWindowMessage,
)

# Business models
from business.models.stream_window import BufferStatus, StreamWindow

# endregion

# region Request Schema Tests


def test_ingestion_start_request_defaults_and_custom_values():
    """Verify default values and explicit overrides for IngestionStartRequest."""
    default_req = IngestionStartRequest()
    assert default_req.clinician_id is None
    assert default_req.window_size == 250
    assert default_req.step == 50
    assert default_req.allow_partial_tail is False
    assert default_req.reload is False
    assert default_req.interval_seconds == pytest.approx(0.4)
    assert default_req.max_windows is None

    clinician_id = uuid.uuid4()
    custom_req = IngestionStartRequest(
        clinician_id=clinician_id,
        window_size=128,
        step=32,
        allow_partial_tail=True,
        reload=True,
        interval_seconds=0.0,
        max_windows=10,
    )
    assert custom_req.clinician_id == clinician_id
    assert custom_req.window_size == 128
    assert custom_req.step == 32
    assert custom_req.allow_partial_tail is True
    assert custom_req.reload is True
    assert custom_req.interval_seconds == pytest.approx(0.0)
    assert custom_req.max_windows == 10


@pytest.mark.parametrize(
    "kwargs",
    [
        {"window_size": 0},
        {"window_size": -5},
        {"step": 0},
        {"step": -1},
        {"interval_seconds": -0.01},
        {"max_windows": 0},
        {"max_windows": -2},
        {"clinician_id": "not-a-uuid"},
    ],
)
def test_ingestion_start_request_rejects_invalid_constraints(kwargs: dict):
    """Verify ValidationError is raised for out-of-range or malformed request fields."""
    with pytest.raises(ValidationError):
        IngestionStartRequest(**kwargs)


# endregion

# region Response Schema Tests


def test_buffer_status_response_from_domain_dataclass():
    """Verify BufferStatusResponse serializes BufferStatus via from_attributes."""
    buf_status = BufferStatus(
        record_id="100",
        pn_dir="mitdb",
        total_samples=1000,
        cursor=250,
        window_size=250,
        step=50,
        exhausted=False,
    )

    resp = BufferStatusResponse.model_validate(buf_status)
    assert resp.record_id == "100"
    assert resp.pn_dir == "mitdb"
    assert resp.total_samples == 1000
    assert resp.cursor == 250
    assert resp.window_size == 250
    assert resp.step == 50
    assert resp.exhausted is False


def test_replay_status_response_with_and_without_buffer():
    """Verify ReplayStatusResponse handles both None and nested BufferStatus snapshots."""
    patient_id = uuid.uuid4()

    empty_status = SimpleNamespace(
        patient_id=patient_id,
        running=False,
        emitted_windows=0,
        buffer=None,
    )
    empty_resp = ReplayStatusResponse.model_validate(empty_status)
    assert empty_resp.patient_id == patient_id
    assert empty_resp.running is False
    assert empty_resp.emitted_windows == 0
    assert empty_resp.buffer is None

    buf_status = BufferStatus(
        record_id="bidmc01",
        pn_dir="bidmc",
        total_samples=500,
        cursor=100,
        window_size=100,
        step=50,
        exhausted=False,
    )
    active_status = SimpleNamespace(
        patient_id=patient_id,
        running=True,
        emitted_windows=2,
        buffer=buf_status,
    )
    active_resp = ReplayStatusResponse.model_validate(active_status)
    assert active_resp.running is True
    assert active_resp.emitted_windows == 2
    assert active_resp.buffer is not None
    assert active_resp.buffer.record_id == "bidmc01"
    assert active_resp.buffer.pn_dir == "bidmc"
    assert active_resp.buffer.cursor == 100


# endregion

# region StreamWindowMessage Tests


def test_stream_window_message_from_domain_with_numpy_array():
    """Verify StreamWindowMessage.from_domain converts numpy signal arrays to lists."""
    signals = np.array([[0.1, -0.2], [0.3, -0.4], [0.5, -0.6]], dtype=np.float32)
    window = StreamWindow(
        record_id="100",
        pn_dir="mitdb",
        sample_rate_hz=360.0,
        channel_names=("MLII", "V5"),
        start_sample=0,
        end_sample=3,
        is_final=False,
        signals=signals,
    )

    msg = StreamWindowMessage.from_domain(window)
    assert msg.record_id == "100"
    assert msg.pn_dir == "mitdb"
    assert msg.sample_rate_hz == pytest.approx(360.0)
    assert msg.channel_names == ("MLII", "V5")
    assert msg.start_sample == 0
    assert msg.end_sample == 3
    assert msg.is_final is False
    assert len(msg.signals) == 3
    assert msg.signals[0][0] == pytest.approx(0.1)
    assert msg.signals[2][1] == pytest.approx(-0.6)


def test_stream_window_message_from_domain_with_nested_lists_and_final_flag():
    """Verify StreamWindowMessage.from_domain preserves nested lists and is_final flag."""
    window = SimpleNamespace(
        record_id="bidmc01",
        pn_dir="bidmc",
        sample_rate_hz=125.0,
        channel_names=["II", "PLETH"],
        start_sample=125,
        end_sample=127,
        is_final=True,
        signals=[[1.0, 0.5], [1.2, 0.6]],
    )

    msg = StreamWindowMessage.from_domain(window)
    assert msg.channel_names == ("II", "PLETH")
    assert msg.is_final is True
    assert msg.signals == [[1.0, 0.5], [1.2, 0.6]]
    payload = msg.model_dump(mode="json")
    assert payload["is_final"] is True
    assert payload["channel_names"] == ["II", "PLETH"]


# endregion
