from typing import Annotated, Final, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from payment_gateway_api.core.domain.authorization import (
    CARD_NUMBER_MAX_LENGTH,
    CARD_NUMBER_MIN_LENGTH,
    CVV_MAX_LENGTH,
    CVV_MIN_LENGTH,
    AuthorizationRequest,
)
from payment_gateway_api.core.domain.models import Currency, Payment, PaymentStatus

# [0-9] and not \d: \d also matches non-ASCII digits.
CARD_NUMBER_PATTERN: Final = rf"^[0-9]{{{CARD_NUMBER_MIN_LENGTH},{CARD_NUMBER_MAX_LENGTH}}}$"
CVV_PATTERN: Final = rf"^[0-9]{{{CVV_MIN_LENGTH},{CVV_MAX_LENGTH}}}$"


class ProcessPaymentRequest(BaseModel):
    """Body of POST /payments. Integers are strict: "100" is refused."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    card_number: Annotated[str, Field(pattern=CARD_NUMBER_PATTERN, examples=["2222405343248877"])]
    expiry_month: Annotated[StrictInt, Field(ge=1, le=12, examples=[4])]
    expiry_year: Annotated[StrictInt, Field(examples=[2030])]
    currency: Currency
    amount: Annotated[
        StrictInt, Field(gt=0, description="In minor currency units: 1050 = 10.50", examples=[1050])
    ]
    cvv: Annotated[str, Field(pattern=CVV_PATTERN, examples=["123"])]

    def to_domain(self) -> AuthorizationRequest:
        return AuthorizationRequest(
            card_number=self.card_number,
            expiry_month=self.expiry_month,
            expiry_year=self.expiry_year,
            currency=self.currency,
            amount=self.amount,
            cvv=self.cvv,
        )


class PaymentResponse(BaseModel):
    """A processed payment. Never contains the full card number or the CVV."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    status: PaymentStatus
    last_four_card_digits: str
    expiry_month: int
    expiry_year: int
    currency: Currency
    amount: int

    @classmethod
    def from_domain(cls, payment: Payment) -> Self:
        return cls(
            id=payment.id,
            status=payment.status,
            last_four_card_digits=payment.card_last_four,
            expiry_month=payment.expiry_month,
            expiry_year=payment.expiry_year,
            currency=payment.currency,
            amount=payment.amount,
        )


class RejectionDetail(BaseModel):
    model_config = ConfigDict(frozen=True)

    field: str
    message: str


class RejectedResponse(BaseModel):
    """422: the request was invalid; the bank was not called and nothing was stored.

    Never echoes the values received, only the field names.
    """

    model_config = ConfigDict(frozen=True)

    status: Literal["Rejected"] = "Rejected"
    errors: list[RejectionDetail]


class ErrorResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    message: str
