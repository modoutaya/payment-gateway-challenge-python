from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.app import create_app
from payment_gateway_api.core.domain.models import Currency
from tests.fakes import AUTH_CODE, DECLINED, FakeBank

VALID_BODY: dict[str, Any] = {
    "card_number": "2222405343248877",
    "expiry_month": 4,
    "expiry_year": 2030,
    "currency": "GBP",
    "amount": 1050,
    "cvv": "123",
}


def test_authorized_payment_returns_201(client: TestClient) -> None:
    response = client.post("/payments", json=VALID_BODY)

    assert response.status_code == 201
    body = response.json()
    assert UUID(body.pop("id"))
    assert body == {
        "status": "Authorized",
        "last_four_card_digits": "8877",
        "expiry_month": 4,
        "expiry_year": 2030,
        "currency": "GBP",
        "amount": 1050,
    }


def test_declined_payment_returns_201() -> None:
    with TestClient(create_app(bank=FakeBank(DECLINED))) as client:
        response = client.post("/payments", json=VALID_BODY)

    assert response.status_code == 201
    assert response.json()["status"] == "Declined"


def test_response_never_contains_card_number_cvv_or_auth_code(client: TestClient) -> None:
    text = client.post("/payments", json=VALID_BODY).text

    assert "2222405343248877" not in text
    assert '"cvv"' not in text
    assert AUTH_CODE not in text


def test_request_is_passed_to_the_bank(client: TestClient, bank: FakeBank) -> None:
    client.post("/payments", json=VALID_BODY)

    [request] = bank.requests
    assert request.card_number == "2222405343248877"
    assert (request.expiry_month, request.expiry_year) == (4, 2030)
    assert (request.currency, request.amount, request.cvv) == (Currency.GBP, 1050, "123")


@pytest.mark.parametrize(
    "changes",
    [
        {"card_number": "2222405343248"},  # 13 digits
        {"card_number": "22224053432488771234"},  # 20 digits
        {"card_number": "٢٢٢٢٤٠٥٣٤٣٢٤٨٨٧٧"},  # non-ASCII digits
        {"card_number": 2222405343248877},  # number instead of string
        {"cvv": "12"},
        {"expiry_month": 13},
        {"expiry_month": "4"},  # string instead of integer
        {"amount": 0},
        {"amount": 10.5},
        {"currency": "JPY"},
        {"unexpected": "field"},
    ],
)
def test_invalid_body_is_refused_without_calling_the_bank(
    client: TestClient, bank: FakeBank, changes: dict[str, Any]
) -> None:
    response = client.post("/payments", json=VALID_BODY | changes)

    assert response.status_code == 422
    [field] = changes
    assert response.json()["status"] == "Rejected"
    assert [error["field"] for error in response.json()["errors"]] == [field]
    assert bank.requests == []


@pytest.mark.parametrize("missing", list(VALID_BODY))
def test_missing_field_is_refused(client: TestClient, bank: FakeBank, missing: str) -> None:
    body = {key: value for key, value in VALID_BODY.items() if key != missing}

    response = client.post("/payments", json=body)

    assert response.status_code == 422
    assert response.json() == {
        "status": "Rejected",
        "errors": [{"field": missing, "message": "Field required"}],
    }
    assert bank.requests == []
