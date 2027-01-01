"""BUSINESS STREAMING (PUB/SUB BROKER)
    Description: In-memory topic broker for single-host clinical signal fan-out.
    Responsibility: Manages subscriptions, bounded subscriber queues, and message publishing in RAM.
    Independence: Depends only on standard library primitives and application exceptions.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from collections import deque
from dataclasses import dataclass
from threading import RLock
from typing import Any
from uuid import uuid4

# Application exceptions
from exceptions import PubSubDeliveryError

# endregion

DEFAULT_QUEUE_MAXLEN = 256

# region Models


@dataclass(slots=True)
class Subscription:
    """Handle representing a subscriber queue bound to a topic."""

    subscription_id: str
    topic: str
    queue: deque[Any]
    drop_oldest: bool = True
    closed: bool = False

    def poll(self) -> Any | None:
        """Pop the oldest queued item if available.

        Returns:
            Next queued message, or None if the queue is empty.
        """
        if not self.queue:
            return None
        return self.queue.popleft()


# endregion

# region Broker


class PubSubBroker:
    """Thread-safe in-memory Pub/Sub broker for streaming events and windows."""

    def __init__(self, *, default_queue_maxlen: int = DEFAULT_QUEUE_MAXLEN) -> None:
        """Initialize the broker with a default per-subscription queue bound.

        Args:
            default_queue_maxlen: Maximum number of buffered messages per subscriber.

        Raises:
            ValueError: If `default_queue_maxlen` is less than 1.
        """
        if default_queue_maxlen < 1:
            raise ValueError("default_queue_maxlen must be >= 1")

        self._default_queue_maxlen = default_queue_maxlen
        self._lock = RLock()
        self._topics: dict[str, dict[str, Subscription]] = {}
        self._closed = False

    def subscribe(
        self,
        topic: str,
        *,
        maxlen: int | None = None,
        drop_oldest: bool = True,
    ) -> Subscription:
        """Register a new subscriber queue on `topic`.

        Args:
            topic: Logical channel or stream identifier.
            maxlen: Optional queue capacity overriding the broker default.
            drop_oldest: If True, evicts the oldest message on overflow; if False,
                raises `PubSubDeliveryError` during publish.

        Returns:
            Active `Subscription` bound to the requested topic.

        Raises:
            ValueError: If `topic` is blank or `maxlen` is less than 1.
            PubSubDeliveryError: If the broker is already closed.
        """
        normalized_topic = self._normalize_topic(topic)
        capacity = self._default_queue_maxlen if maxlen is None else maxlen
        if capacity < 1:
            raise ValueError("maxlen must be >= 1")

        with self._lock:
            self._ensure_open()
            sub_id = uuid4().hex
            subscription = Subscription(
                subscription_id=sub_id,
                topic=normalized_topic,
                queue=deque(maxlen=capacity),
                drop_oldest=drop_oldest,
            )
            subscribers = self._topics.setdefault(normalized_topic, {})
            subscribers[sub_id] = subscription
            return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        """Remove and close a subscription from its topic.

        Args:
            subscription: Subscription handle to detach.
        """
        with self._lock:
            subscribers = self._topics.get(subscription.topic)
            if subscribers is not None:
                subscribers.pop(subscription.subscription_id, None)
                if not subscribers:
                    self._topics.pop(subscription.topic, None)
            subscription.closed = True
            subscription.queue.clear()

    def publish(self, topic: str, payload: Any) -> int:
        """Publish a payload to all active subscribers of `topic`.

        Args:
            topic: Target topic name.
            payload: Message, window, or event object to fan out.

        Returns:
            Number of subscribers that received the message.

        Raises:
            ValueError: If `topic` is blank.
            PubSubDeliveryError: If the broker is closed or a strict subscriber
                (`drop_oldest=False`) has a full queue.
        """
        normalized_topic = self._normalize_topic(topic)

        with self._lock:
            self._ensure_open()
            subscribers = self._topics.get(normalized_topic)
            if not subscribers:
                return 0

            delivered = 0
            for sub in tuple(subscribers.values()):
                if sub.closed:
                    continue
                if len(sub.queue) == sub.queue.maxlen:
                    if not sub.drop_oldest:
                        raise PubSubDeliveryError(
                            f"Subscriber {sub.subscription_id} queue full on topic '{normalized_topic}'"
                        )
                    sub.queue.popleft()
                sub.queue.append(payload)
                delivered += 1
            return delivered

    def subscriber_count(self, topic: str) -> int:
        """Return the number of active subscribers on `topic`.

        Args:
            topic: Topic name to inspect.

        Returns:
            Active subscriber count.
        """
        normalized_topic = self._normalize_topic(topic)
        with self._lock:
            subscribers = self._topics.get(normalized_topic)
            return len(subscribers) if subscribers else 0

    def close(self) -> None:
        """Close the broker and clear all active subscriptions."""
        with self._lock:
            self._closed = True
            for subscribers in self._topics.values():
                for sub in subscribers.values():
                    sub.closed = True
                    sub.queue.clear()
            self._topics.clear()

    # region Helpers

    @staticmethod
    def _normalize_topic(topic: str) -> str:
        """Validate and normalize a topic identifier.

        Args:
            topic: Raw topic string.

        Returns:
            Stripped topic identifier.

        Raises:
            ValueError: If `topic` is empty or whitespace.
        """
        normalized = topic.strip()
        if not normalized:
            raise ValueError("topic must be a non-empty string")
        return normalized

    def _ensure_open(self) -> None:
        """Ensure the broker has not been closed.

        Raises:
            PubSubDeliveryError: If the broker is closed.
        """
        if self._closed:
            raise PubSubDeliveryError("PubSubBroker is closed")

    # endregion


# endregion