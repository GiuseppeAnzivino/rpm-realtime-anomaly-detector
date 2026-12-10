import uuid

import httpx
import pytest

from integration.gateway_notifier import GatewayNotifier

GATEWAY = "http://gateway-service:8000"
KEY = "k" * 32
USER_ID = uuid.uuid4()


@pytest.fixture(name="sent")
def fixture_sent():
    return []


@pytest.fixture(name="notifier")
def fixture_notifier(sent):
    def handler(request):
        sent.append(request)
        return httpx.Response(204)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GatewayNotifier(GATEWAY, KEY, client=client)


@pytest.fixture(name="failing_notifier", params=["server-error", "network-error"])
def fixture_failing_notifier(request):
    def handler(http_request):
        if request.param == "network-error":
            raise httpx.ConnectError("gateway down", request=http_request)
        return httpx.Response(500)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GatewayNotifier(GATEWAY, KEY, client=client)


def test_sends_the_user_id_to_the_internal_endpoint(notifier, sent):
    notifier.notify_revoked(USER_ID)

    assert len(sent) == 1
    assert sent[0].method == "POST"
    assert str(sent[0].url) == f"{GATEWAY}/internal/revocations"
    assert sent[0].content == f'{{"user_id":"{USER_ID}"}}'.encode()


def test_sends_the_shared_key(notifier, sent):
    notifier.notify_revoked(USER_ID)

    assert sent[0].headers["X-Internal-Key"] == KEY


def test_trailing_slash_of_the_gateway_url_is_ignored(sent):
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: (sent.append(request), httpx.Response(204))[1])
    )

    GatewayNotifier(GATEWAY + "/", KEY, client=client).notify_revoked(USER_ID)

    assert str(sent[0].url) == f"{GATEWAY}/internal/revocations"


def test_a_failed_notice_does_not_raise_and_is_logged(failing_notifier, caplog):
    failing_notifier.notify_revoked(USER_ID)

    assert "Could not notify the gateway" in caplog.text

def test_a_network_error_is_retried_once_and_can_succeed(caplog):
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ConnectError("gateway restarting", request=request)
        return httpx.Response(204)

    client = httpx.Client(transport=httpx.MockTransport(handler))

    GatewayNotifier(GATEWAY, KEY, client=client).notify_revoked(USER_ID)

    assert len(calls) == 2
    assert "Could not notify the gateway" not in caplog.text


def test_a_network_error_is_retried_only_once(caplog):
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ConnectError("gateway down", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))

    GatewayNotifier(GATEWAY, KEY, client=client).notify_revoked(USER_ID)

    assert len(calls) == 2
    assert "Could not notify the gateway" in caplog.text


@pytest.mark.parametrize("status", [401, 500])
def test_an_error_response_is_not_retried(status, caplog):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status)

    client = httpx.Client(transport=httpx.MockTransport(handler))

    GatewayNotifier(GATEWAY, KEY, client=client).notify_revoked(USER_ID)

    assert len(calls) == 1
    assert "Could not notify the gateway" in caplog.text