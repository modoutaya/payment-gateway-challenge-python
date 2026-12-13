from dataclasses import dataclass, field
from typing import Final

from payment_gateway_api.core.domain.models import Currency
from payment_gateway_api.core.domain.validation import is_ascii_digits

CARD_NUMBER_MIN_LENGTH: Final = 14
CARD_NUMBER_MAX_LENGTH: Final = 19
CVV_MIN_LENGTH: Final = 3
CVV_MAX_LENGTH: Final = 4


@dataclass(frozen=True, slots=True, kw_only=True)
class AuthorizationRequest:
    """What the acquiring bank needs to authorize a payment.

    Carries the full card number and the CVV: it must only be sent to the
    bank, never stored or logged. Both are left out of repr() so that they
    cannot leak through logs or tracebacks.

    Raises:
        ValueError: a field has an invalid format. Messages never contain the
            card number or the CVV.
    """

    card_number: str = field(repr=False)
    expiry_month: int
    expiry_year: int
    currency: Currency
    amount: int  # minor currency unit
    cvv: str = field(repr=False)

    def __post_init__(self) -> None:
        if not (
            is_ascii_digits(self.card_number)
            and CARD_NUMBER_MIN_LENGTH <= len(self.card_number) <= CARD_NUMBER_MAX_LENGTH
        ):
            raise ValueError(
                f"card_number must be {CARD_NUMBER_MIN_LENGTH} to {CARD_NUMBER_MAX_LENGTH} digits"
            )
        if not (is_ascii_digits(self.cvv) and CVV_MIN_LENGTH <= len(self.cvv) <= CVV_MAX_LENGTH):
            raise ValueError(f"cvv must be {CVV_MIN_LENGTH} or {CVV_MAX_LENGTH} digits")
        if not 1 <= self.expiry_month <= 12:
            raise ValueError("expiry_month must be between 1 and 12")
        if self.amount <= 0:
            raise ValueError("amount must be a positive integer in minor currency units")


@dataclass(frozen=True, slots=True, kw_only=True)
class AuthorizationResult:
    """The bank's answer: authorization_code is set if and only if authorized."""

    authorized: bool
    authorization_code: str | None
