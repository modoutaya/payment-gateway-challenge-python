import json
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager

import httpx2
import pytest

from payment_gateway_api.adapters.simulator_bank import SimulatorBankClient
from payment_gateway_api.core.domain.authorization import AuthorizationRequest, AuthorizationResult
from payment_gateway_api.core.domain.errors import AcquiringBankError
from payment_gateway_api.core.domain.models import Currency

pytestmark = pytest.mark.anyio

AUTH_CODE = "0bb07405-6d44-4b50-a14f-7ae0beff13ad"
REQUEST = AuthorizationRequest(
    card_number="2222405343248877",
    expiry_month=4,
    expiry_year=2030,
    currency=Currency.GBP,
    amount=100,
    cvv="123",
)

Handler = Callable[[httpx2.Request], httpx2.Response]


@asynccontextmanager
async def simulator(handler: Handler) -> AsyncGenerator[SimulatorBankClient]:
    transport = httpx2.MockTransport(handler)
    async with httpx2.AsyncClient(transport=transport, base_url="http://bank") as http_client:
        yield SimulatorBankClient(http_client)


async def test_sends_the_simulator_request_format() -> None:
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(200, json={"authorized": True, "authorization_code": AUTH_CODE})

    async with simulator(handler) as bank:
        await bank.authorize(REQUEST)

    assert sent[0].method == "POST"
    assert sent[0].url.path == "/payments"
    assert json.loads(sent[0].content) == {
        "card_number": "2222405343248877",
        "expiry_date": "04/2030",
        "currency": "GBP",
        "amount": 100,
        "cvv": "123",
    }


async def test_authorized() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"authorized": True, "authorization_code": AUTH_CODE})

    async with simulator(handler) as bank:
        result = await bank.authorize(REQUEST)

    assert result == AuthorizationResult(authorized=True, authorization_code=AUTH_CODE)


async def test_declined() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"authorized": False, "authorization_code": ""})

    async with simulator(handler) as bank:
        result = await bank.authorize(REQUEST)

    assert result == AuthorizationResult(authorized=False, authorization_code=None)


@pytest.mark.parametrize("status_code", [503, 400])
async def test_non_200_status_raises_bank_error(status_code: int) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status_code, json={})

    async with simulator(handler) as bank:
        with pytest.raises(AcquiringBankError, match=f"HTTP {status_code}"):
            await bank.authorize(REQUEST)


@pytest.mark.parametrize(
    "error",
    [httpx2.ReadTimeout("timed out"), httpx2.ConnectError("connection refused")],
)
async def test_transport_error_raises_bank_error(error: httpx2.HTTPError) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise error

    async with simulator(handler) as bank:
        with pytest.raises(AcquiringBankError, match="unreachable"):
            await bank.authorize(REQUEST)


@pytest.mark.parametrize(
    "content",
    [
        b"not json",
        b'{"authorized": true}',
    ],
)
async def test_unreadable_response_raises_bank_error(content: bytes) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, content=content)

    async with simulator(handler) as bank:
        with pytest.raises(AcquiringBankError, match="unreadable"):
            await bank.authorize(REQUEST)


async def test_authorized_without_code_raises_bank_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"authorized": True, "authorization_code": ""})

    async with simulator(handler) as bank:
        with pytest.raises(AcquiringBankError, match="without an authorization code"):
            await bank.authorize(REQUEST)
