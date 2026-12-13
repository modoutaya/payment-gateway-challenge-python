import logging
from collections.abc import Iterator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.logs import JsonFormatter, RequestIdFilter
from tests.api.test_payments import VALID_BODY


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    # The same filter as in production, so that records carry the request id.
    request_id_filter = RequestIdFilter()
    caplog.handler.addFilter(request_id_filter)
    with caplog.at_level(logging.DEBUG):
        yield caplog
    caplog.handler.removeFilter(request_id_filter)


def records(caplog: pytest.LogCaptureFixture, message: str) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.getMessage() == message]


def test_a_new_request_id_is_generated_and_returned(client: TestClient) -> None:
    first = client.get("/health").headers["X-Request-ID"]
    second = client.get("/health").headers["X-Request-ID"]

    assert UUID(first) != UUID(second)


def test_the_client_request_id_is_ignored(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "chosen-by-client"})

    assert UUID(response.headers["X-Request-ID"])


def test_each_request_is_logged_with_its_id(
    client: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    request_id = client.get("/health").headers["X-Request-ID"]

    [record] = records(logs, "request handled")
    expected = {"method": "GET", "path": "/health", "status": 200, "request_id": request_id}
    assert {key: record.__dict__[key] for key in expected} == expected


def test_processed_payment_is_logged_with_its_request_id(
    client: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    response = client.post("/payments", json=VALID_BODY)
    payment_id = response.json()["id"]

    [record] = records(logs, "payment processed")
    assert record.__dict__["payment_id"] == payment_id
    assert record.__dict__["status"] == "Authorized"
    assert isinstance(record.__dict__["bank_latency_ms"], int)
    assert record.__dict__["request_id"] == response.headers["X-Request-ID"]


def test_rejection_logs_field_names_only(
    client: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    client.post("/payments", json=VALID_BODY | {"cvv": "12"})

    [record] = records(logs, "request rejected")
    assert record.__dict__["fields"] == ["cvv"]


def test_logs_never_contain_card_number_or_cvv(
    client: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    payment_id = client.post("/payments", json=VALID_BODY).json()["id"]
    client.get(f"/payments/{payment_id}")
    client.post("/payments", json=VALID_BODY | {"cvv": "12"})
    client.post("/payments", json={k: v for k, v in VALID_BODY.items() if k != "cvv"})

    formatter = JsonFormatter()
    text = "\n".join(formatter.format(record) for record in logs.records)
    assert logs.records
    assert VALID_BODY["card_number"] not in text
    assert f'"{VALID_BODY["cvv"]}"' not in text
    assert '"12"' not in text
