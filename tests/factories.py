from typing import Any
from uuid import uuid4

from payment_gateway_api.core.domain.authorization import AuthorizationRequest
from payment_gateway_api.core.domain.models import Currency, Payment, PaymentStatus


def make_authorization_request(**overrides: Any) -> AuthorizationRequest:
    """Return a valid request (card valid until 04/2030); keyword arguments replace fields."""
    fields: dict[str, Any] = {
        "card_number": "2222405343248877",
        "expiry_month": 4,
        "expiry_year": 2030,
        "currency": Currency.GBP,
        "amount": 1050,
        "cvv": "123",
    }
    return AuthorizationRequest(**(fields | overrides))


def make_payment(**overrides: Any) -> Payment:
    """Return a valid Authorized payment; keyword arguments replace its fields.

    A fresh random id is generated on each call unless `id` is given.
    """
    fields: dict[str, Any] = {
        "id": uuid4(),
        "status": PaymentStatus.AUTHORIZED,
        "card_last_four": "8877",
        "expiry_month": 4,
        "expiry_year": 2030,
        "currency": Currency.GBP,
        "amount": 1050,
        "authorization_code": "0bb07405-6d44-4b50-a14f-7ae0beff13ad",
    }
    return Payment(**(fields | overrides))
