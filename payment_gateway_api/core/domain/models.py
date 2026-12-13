"""Payment domain model: plain Python, independent of FastAPI and of the bank."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final
from uuid import UUID

from payment_gateway_api.core.domain.validation import is_ascii_digits

# Only the last digits of the card number are kept
CARD_LAST_FOUR_LENGTH: Final = 4


class PaymentStatus(StrEnum):
    """Outcome of a payment the bank has processed.

    "Rejected" is not a status: a rejected request never reaches the bank and
    no payment is created, so it only exists as an API error response.
    """

    AUTHORIZED = "Authorized"
    DECLINED = "Declined"


class Currency(StrEnum):
    """ISO 4217 codes the gateway accepts (the spec allows at most three)."""

    USD = "USD"
    GBP = "GBP"
    EUR = "EUR"


@dataclass(frozen=True, slots=True, kw_only=True)
class Payment:
    """A payment the bank has answered.

    Holds no full card number and no CVV: only the last four digits are kept.
    """

    id: UUID
    status: PaymentStatus
    card_last_four: str
    expiry_month: int
    expiry_year: int
    currency: Currency
    amount: int  # minor currency unit, e.g. 1050 = 10.50 USD
    authorization_code: str | None  # set by the bank when authorized

    def __post_init__(self) -> None:
        if len(self.card_last_four) != CARD_LAST_FOUR_LENGTH or not is_ascii_digits(
            self.card_last_four
        ):
            raise ValueError(f"card_last_four must be exactly {CARD_LAST_FOUR_LENGTH} digits")
        if self.status is PaymentStatus.AUTHORIZED and self.authorization_code is None:
            raise ValueError("an authorized payment requires an authorization code")
        if self.status is PaymentStatus.DECLINED and self.authorization_code is not None:
            raise ValueError("a declined payment has no authorization code")
