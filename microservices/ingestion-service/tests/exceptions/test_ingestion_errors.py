"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for ingestion exception hierarchy.
    Responsibility: Verifies inheritance relationships, exception messages, base-class catching,
    and cause chaining for ingestion errors.
    Independence: Pure unit tests with no external dependencies or fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Third party
import pytest

# Application exceptions
from exceptions import (
    IngestionError,
    PubSubDeliveryError,
    StreamMetadataError,
    StreamStateError,
    UpstreamFetchError,
    UpstreamRateLimitError,
)

# endregion

# region Tests


def test_ingestion_error_inherits_from_exception():
    """Verify IngestionError is a standard Exception preserving message and args."""
    error = IngestionError("base ingestion failure")

    assert isinstance(error, Exception)
    assert str(error) == "base ingestion failure"
    assert error.args == ("base ingestion failure",)


@pytest.mark.parametrize(
    ("exc_cls", "expected_bases"),
    [
        (UpstreamFetchError, (IngestionError, Exception)),
        (UpstreamRateLimitError, (UpstreamFetchError, IngestionError, Exception)),
        (StreamMetadataError, (IngestionError, Exception)),
        (StreamStateError, (IngestionError, Exception)),
        (PubSubDeliveryError, (IngestionError, Exception)),
    ],
)
def test_exception_hierarchy_and_inheritance(
    exc_cls: type[IngestionError],
    expected_bases: tuple[type[BaseException], ...],
):
    """Verify each ingestion error subclass matches its expected inheritance chain."""
    assert issubclass(exc_cls, IngestionError)
    for base in expected_bases:
        assert issubclass(exc_cls, base)

    instance = exc_cls("boom")
    assert isinstance(instance, IngestionError)
    assert str(instance) == "boom"


@pytest.mark.parametrize(
    "exc_cls",
    [
        UpstreamFetchError,
        UpstreamRateLimitError,
        StreamMetadataError,
        StreamStateError,
        PubSubDeliveryError,
    ],
)
def test_exceptions_can_be_caught_as_ingestion_error(exc_cls: type[IngestionError]):
    """Verify all ingestion errors are catchable via IngestionError."""
    with pytest.raises(IngestionError, match="failure detail"):
        raise exc_cls("failure detail")


def test_upstream_rate_limit_error_is_catchable_as_upstream_fetch_error():
    """Verify UpstreamRateLimitError is a specialized UpstreamFetchError."""
    with pytest.raises(UpstreamFetchError, match="HTTP 429"):
        raise UpstreamRateLimitError("HTTP 429")


def test_exception_chaining_preserves_cause():
    """Verify explicit exception chaining preserves __cause__."""
    root = TimeoutError("connection timed out")

    with pytest.raises(UpstreamFetchError) as exc_info:
        try:
            raise root
        except TimeoutError as err:
            raise UpstreamFetchError("failed to fetch record") from err

    assert exc_info.value.__cause__ is root


# endregion
