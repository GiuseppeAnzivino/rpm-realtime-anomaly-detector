"""TEST SUITE (UNIT TESTS)
    Description: Tests of the business.streaming package.
    Responsibility: Verifies the public names and that re-exported symbols match the submodules.
    Independence: Pure in-memory package check; no database or external services required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Business streaming layer
import business.streaming as package
from business.streaming import pubsub_broker, stream_buffer

# endregion

# region Package Tests


def test_all_lists_the_exported_names():
    """Verify that __all__ lists the exported streaming symbols."""
    assert sorted(package.__all__) == [
        "DEFAULT_QUEUE_MAXLEN",
        "PubSubBroker",
        "StreamBuffer",
        "Subscription",
    ]


def test_exports_are_the_module_objects():
    """Verify that re-exported symbols match those defined in the streaming submodules."""
    assert package.DEFAULT_QUEUE_MAXLEN is pubsub_broker.DEFAULT_QUEUE_MAXLEN
    assert package.PubSubBroker is pubsub_broker.PubSubBroker
    assert package.Subscription is pubsub_broker.Subscription
    assert package.StreamBuffer is stream_buffer.StreamBuffer


# endregion
