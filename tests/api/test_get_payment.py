from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.api.errors import PAYMENT_NOT_FOUND_MESSAGE
from tests.api.test_payments import VALID_BODY


def test_get_returns_the_processed_payment(client: TestClient) -> None:
    created = client.post("/payments", json=VALID_BODY).json()

    response = client.get(f"/payments/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


@pytest.mark.parametrize(
    "payment_id",
    [
        str(uuid4()),  # well formed, unknown
        "abc",  # malformed
    ],
)
def test_unknown_or_malformed_id_returns_404(client: TestClient, payment_id: str) -> None:
    response = client.get(f"/payments/{payment_id}")

    assert response.status_code == 404
    assert response.json() == {"message": PAYMENT_NOT_FOUND_MESSAGE}
