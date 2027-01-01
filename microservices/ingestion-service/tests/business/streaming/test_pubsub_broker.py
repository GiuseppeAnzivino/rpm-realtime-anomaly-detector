"""TEST SUITE (UNIT TESTS)
    Description: Unit tests for PubSubBroker and Subscription.
    Responsibility: Verifies FIFO polling, topic validation, subscription lifecycle,
    fan-out publishing, bounded queue overflow policies, and broker shutdown semantics.
    Independence: Pure in-memory unit tests; no external services or conftest fixtures required.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections import deque

# Third party
import pytest

# Business streaming
from business.streaming import DEFAULT_QUEUE_MAXLEN, PubSubBroker, Subscription

# Application exceptions
from exceptions import PubSubDeliveryError

# endregion

# region Fixtures


@pytest.fixture(name="broker")
def fixture_broker() -> PubSubBroker:
    """Provide a fresh PubSubBroker with a small default queue bound."""
    return PubSubBroker(default_queue_maxlen=3)


# endregion

# region Subscription Tests


def test_subscription_poll_returns_fifo_and_none_when_empty():
    """Verify Subscription.poll drains queued items in FIFO order and returns None when empty."""
    queue = deque(["msg-1", "msg-2"])
    sub = Subscription(subscription_id="sub-1", topic="ecg", queue=queue)

    assert sub.poll() == "msg-1"
    assert sub.poll() == "msg-2"
    assert sub.poll() is None


# endregion

# region Validation & Lifecycle Tests


@pytest.mark.parametrize("invalid_maxlen", [0, -1, -10])
def test_init_rejects_non_positive_default_queue_maxlen(invalid_maxlen: int):
    """Verify PubSubBroker rejects default_queue_maxlen less than 1."""
    with pytest.raises(ValueError, match="default_queue_maxlen must be >= 1"):
        PubSubBroker(default_queue_maxlen=invalid_maxlen)


def test_subscribe_normalizes_topic_and_uses_default_maxlen(broker: PubSubBroker):
    """Verify subscribe strips topic names and inherits broker default_queue_maxlen."""
    default_broker = PubSubBroker()
    try:
        sub = default_broker.subscribe("  ecg.100  ")
        assert sub.topic == "ecg.100"
        assert sub.queue.maxlen == DEFAULT_QUEUE_MAXLEN
        assert sub.drop_oldest is True
        assert sub.closed is False
        assert default_broker.subscriber_count("ecg.100") == 1
    finally:
        default_broker.close()


@pytest.mark.parametrize("blank_topic", ["", "   ", "\t"])
def test_subscribe_rejects_blank_topic(broker: PubSubBroker, blank_topic: str):
    """Verify subscribe raises ValueError on blank or whitespace-only topics."""
    with pytest.raises(ValueError, match="topic must be a non-empty string"):
        broker.subscribe(blank_topic)


@pytest.mark.parametrize("invalid_maxlen", [0, -2])
def test_subscribe_rejects_non_positive_maxlen(broker: PubSubBroker, invalid_maxlen: int):
    """Verify subscribe rejects explicit maxlen values less than 1."""
    with pytest.raises(ValueError, match="maxlen must be >= 1"):
        broker.subscribe("ecg.100", maxlen=invalid_maxlen)


def test_unsubscribe_detaches_closes_and_clears_queue(broker: PubSubBroker):
    """Verify unsubscribe removes the subscription, marks it closed, and clears buffered items."""
    sub = broker.subscribe("ecg.100")
    broker.publish("ecg.100", "sample-1")

    broker.unsubscribe(sub)

    assert sub.closed is True
    assert list(sub.queue) == []
    assert broker.subscriber_count("ecg.100") == 0


def test_unsubscribe_is_idempotent_for_unknown_subscription(broker: PubSubBroker):
    """Verify unsubscribing an already detached subscription does not raise."""
    sub = Subscription(subscription_id="missing", topic="ecg.100", queue=deque(maxlen=2))
    broker.unsubscribe(sub)

    assert sub.closed is True
    assert list(sub.queue) == []


# endregion

# region Publish & Overflow Tests


def test_publish_returns_zero_when_no_subscribers(broker: PubSubBroker):
    """Verify publish returns 0 when no active subscribers exist on the topic."""
    assert broker.publish("ecg.100", {"seq": 1}) == 0


def test_publish_fans_out_to_all_subscribers_and_skips_closed(broker: PubSubBroker):
    """Verify publish delivers to every active subscriber and skips handles marked closed."""
    sub_a = broker.subscribe("ecg.100")
    sub_b = broker.subscribe("ecg.100")
    sub_closed = broker.subscribe("ecg.100")
    sub_closed.closed = True

    delivered = broker.publish("ecg.100", "window-1")

    assert delivered == 2
    assert sub_a.poll() == "window-1"
    assert sub_b.poll() == "window-1"
    assert sub_closed.poll() is None


def test_publish_drops_oldest_when_drop_oldest_enabled(broker: PubSubBroker):
    """Verify overflow evicts the oldest message when drop_oldest is True."""
    sub = broker.subscribe("ecg.100", maxlen=2, drop_oldest=True)

    broker.publish("ecg.100", "m1")
    broker.publish("ecg.100", "m2")
    broker.publish("ecg.100", "m3")

    assert sub.poll() == "m2"
    assert sub.poll() == "m3"
    assert sub.poll() is None


def test_publish_raises_when_drop_oldest_disabled_and_queue_full(broker: PubSubBroker):
    """Verify overflow raises PubSubDeliveryError when drop_oldest is False."""
    sub = broker.subscribe("ecg.100", maxlen=2, drop_oldest=False)

    broker.publish("ecg.100", "m1")
    broker.publish("ecg.100", "m2")

    with pytest.raises(PubSubDeliveryError, match="queue full"):
        broker.publish("ecg.100", "m3")

    assert sub.poll() == "m1"
    assert sub.poll() == "m2"


@pytest.mark.parametrize("blank_topic", ["", "   "])
def test_publish_and_subscriber_count_reject_blank_topic(
    broker: PubSubBroker,
    blank_topic: str,
):
    """Verify publish and subscriber_count reject blank topics."""
    with pytest.raises(ValueError, match="topic must be a non-empty string"):
        broker.publish(blank_topic, "payload")

    with pytest.raises(ValueError, match="topic must be a non-empty string"):
        broker.subscriber_count(blank_topic)


# endregion

# region Close Tests


def test_close_closes_subscriptions_clears_queues_and_blocks_operations(broker: PubSubBroker):
    """Verify close detaches all subscriptions, clears queues, and rejects future operations."""
    sub_a = broker.subscribe("ecg.100")
    sub_b = broker.subscribe("ecg.101")
    broker.publish("ecg.100", "pending")

    broker.close()

    assert sub_a.closed is True
    assert sub_b.closed is True
    assert list(sub_a.queue) == []
    assert broker.subscriber_count("ecg.100") == 0

    with pytest.raises(PubSubDeliveryError, match="closed"):
        broker.subscribe("ecg.100")

    with pytest.raises(PubSubDeliveryError, match="closed"):
        broker.publish("ecg.100", "after-close")


# endregion
