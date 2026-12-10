"""
PRESENTATION LAYER (GATEWAY NOTIFIER)
Description: Notifies the gateway-service that a clinician account was revoked.
Responsibility: Sends the internal revocation notice over HTTP, so the gateway can close the websocket sessions of that user.
Independence: Never raises: the revocation is already stored when the notice is sent, so a failed notice is only logged.
"""

import logging
import uuid

import httpx

logger = logging.getLogger(__name__)


class GatewayNotifier:
    """Sends the revocation notice to the gateway, authenticated with the shared key."""

    def __init__(
        self,
        gateway_url: str,
        api_key: str,
        timeout: float = 2.0,
        client: httpx.Client | None = None,
    ) -> None:
        """
            Initialize the notifier.

            Args:
                gateway_url: Base URL of the gateway, for example http://gateway-service:8000.
                api_key: The key shared with the gateway.
                timeout: Seconds to wait for the gateway before giving up.
                client: HTTP client to use; one is created if omitted (tests inject a mock).
        """
        self._url = f"{gateway_url.rstrip('/')}/internal/revocations"
        self._api_key = api_key
        self._client = client or httpx.Client(timeout=timeout)

    def notify_revoked(self, user_id: uuid.UUID) -> None:
        """
            Tell the gateway to close the sessions of a revoked user.

            A network error is retried once; any other failure is not. Never
            raises: when the notice cannot be delivered a warning is logged.

            Args:
                user_id: The identifier of the revoked user.
        """
        for attempt in (1, 2):
            try:
                response = self._client.post(
                    self._url,
                    json={"user_id": str(user_id)},
                    headers={"X-Internal-Key": self._api_key},
                )
                response.raise_for_status()
                return
            except httpx.TransportError as error:
                if attempt == 2:
                    logger.warning(
                        "Could not notify the gateway of the revocation of %s: %s",
                        user_id, error,
                    )
            except httpx.HTTPError as error:
                logger.warning(
                    "Could not notify the gateway of the revocation of %s: %s",
                    user_id, error,
                )
                return