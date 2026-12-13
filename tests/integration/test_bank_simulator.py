"""End-to-end tests against the real bank simulator. Run with `make test-integration`."""

import time
from collections.abc import Iterator
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.adapters.simulator_bank import SimulatorBankClient
from payment_gateway_api.app import create_app
from payment_gateway_api.config import Settings
from tests.api.test_payments import VALID_BODY

pytestmark = pytest.mark.integration

STARTUP_TIMEOUT_SECONDS = 15


def wait_for_simulator(base_url: str) -> None:
    # Mountebank accepts connections a moment after its container starts. Any
    # HTTP answer (400 for an unknown route) means the imposter is up.
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while True:
        try:
            httpx2.get(base_url)
            return
        except httpx2.TransportError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.5)


@pytest.fixture
def client() -> Iterator[TestClient]:
    # Same wiring as main.py; BANK_BASE_URL is required, as in production.
    settings = Settings()
    wait_for_simulator(str(settings.bank_base_url))
    http_client = httpx2.AsyncClient(
        base_url=str(settings.bank_base_url), timeout=settings.bank_timeout_seconds
    )
    app = create_app(bank=SimulatorBankClient(http_client), on_shutdown=[http_client.aclose])
    with TestClient(app) as test_client:
        yield test_client


def pay_with_card_ending(client: TestClient, last_digit: str) -> httpx2.Response:
    body: dict[str, Any] = VALID_BODY | {"card_number": VALID_BODY["card_number"][:-1] + last_digit}
    return client.post("/payments", json=body)


def test_odd_last_digit_is_authorized(client: TestClient) -> None:
    response = pay_with_card_ending(client, "1")

    assert response.status_code == 201
    assert response.json()["status"] == "Authorized"


def test_even_last_digit_is_declined(client: TestClient) -> None:
    response = pay_with_card_ending(client, "2")

    assert response.status_code == 201
    assert response.json()["status"] == "Declined"


def test_last_digit_zero_gives_502_and_stores_nothing(client: TestClient) -> None:
    response = pay_with_card_ending(client, "0")

    assert response.status_code == 502
    assert "id" not in response.json()


def test_processed_payment_can_be_retrieved(client: TestClient) -> None:
    created = pay_with_card_ending(client, "1").json()

    response = client.get(f"/payments/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created
