import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.api.errors import BANK_ERROR_MESSAGE
from payment_gateway_api.app import create_app
from payment_gateway_api.core.domain.errors import AcquiringBankError
from tests.api.test_payments import VALID_BODY
from tests.fakes import FakeBank

CARD_NUMBER = VALID_BODY["card_number"]
CVV = VALID_BODY["cvv"]


def test_expired_card_is_rejected_without_calling_the_bank(
    client: TestClient, bank: FakeBank
) -> None:
    response = client.post("/payments", json=VALID_BODY | {"expiry_year": 2000})

    assert response.status_code == 422
    assert response.json() == {
        "status": "Rejected",
        "errors": [{"field": "expiry_year", "message": "the card has expired"}],
    }
    assert bank.requests == []


@pytest.mark.parametrize(
    "body",
    [
        VALID_BODY | {"cvv": "12"},  # FastAPI's default would echo "12"
        VALID_BODY | {"card_number": CARD_NUMBER + "1234"},  # it would echo the number
        {key: value for key, value in VALID_BODY.items() if key != "cvv"},  # the whole body
    ],
)
def test_rejection_never_echoes_card_data(client: TestClient, body: dict[str, Any]) -> None:
    text = client.post("/payments", json=body).text

    assert CARD_NUMBER not in text
    assert f'"{CVV}"' not in text
    assert '"12"' not in text
    assert "input" not in text


@pytest.mark.parametrize(
    ("content", "expected_field"),
    [
        (b'{"card_number": "2222405343248877",', "body"),  # malformed JSON
        (b"[1]", "body"),  # not an object
        (b"", "body"),  # no body
    ],
)
def test_unreadable_body_is_rejected(
    client: TestClient, content: bytes, expected_field: str
) -> None:
    response = client.post(
        "/payments", content=content, headers={"content-type": "application/json"}
    )

    assert response.status_code == 422
    assert response.json()["status"] == "Rejected"
    assert [error["field"] for error in response.json()["errors"]] == [expected_field]
    assert CARD_NUMBER not in response.text


def test_bank_error_returns_502_without_internal_details(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bank = FakeBank(AcquiringBankError("bank answered HTTP 503"))

    with (
        caplog.at_level(logging.WARNING),
        TestClient(create_app(bank=bank)) as client,
    ):
        response = client.post("/payments", json=VALID_BODY)

    assert response.status_code == 502
    assert response.json() == {"message": BANK_ERROR_MESSAGE}
    assert "bank answered HTTP 503" in caplog.text
    assert CARD_NUMBER not in caplog.text
