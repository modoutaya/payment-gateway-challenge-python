from collections.abc import Sequence
from dataclasses import dataclass


class AcquiringBankError(Exception):
    """The bank gave no usable answer (unreachable, timeout, error, invalid reply)."""


@dataclass(frozen=True, slots=True)
class RejectionReason:
    field: str
    message: str


class PaymentRejectedError(Exception):
    """The request breaks a business rule: the bank was not called and no payment exists."""

    def __init__(self, reasons: Sequence[RejectionReason]) -> None:
        super().__init__("; ".join(f"{reason.field}: {reason.message}" for reason in reasons))
        self.reasons = tuple(reasons)


class PaymentNotFoundError(Exception):
    """No payment has this id. The id is kept as received: it may not be well formed."""

    def __init__(self, payment_id: str) -> None:
        super().__init__(f"payment {payment_id} not found")
        self.payment_id = payment_id
