import logging
import time
from collections.abc import Callable
from datetime import date
from uuid import UUID, uuid4

from payment_gateway_api.core.domain.authorization import AuthorizationRequest
from payment_gateway_api.core.domain.errors import (
    PaymentNotFoundError,
    PaymentRejectedError,
    RejectionReason,
)
from payment_gateway_api.core.domain.models import CARD_LAST_FOUR_LENGTH, Payment, PaymentStatus
from payment_gateway_api.core.domain.validation import is_card_expired
from payment_gateway_api.core.ports import AcquiringBank, PaymentRepository

logger = logging.getLogger(__name__)


class PaymentService:
    """Processes and retrieves payments. Knows nothing about HTTP."""

    def __init__(
        self,
        *,
        bank: AcquiringBank,
        repository: PaymentRepository,
        today: Callable[[], date],
    ) -> None:
        self._bank = bank
        self._repository = repository
        self._today = today

    async def process(self, request: AuthorizationRequest) -> Payment:
        """Check business rules, ask the bank, then store and return the payment.

        Raises:
            PaymentRejectedError: the card has expired; the bank is not called
                and nothing is stored.
            AcquiringBankError: no usable answer from the bank; nothing is stored.
        """
        if is_card_expired(
            expiry_month=request.expiry_month,
            expiry_year=request.expiry_year,
            today=self._today(),
        ):
            raise PaymentRejectedError(
                [RejectionReason(field="expiry_year", message="the card has expired")]
            )

        started = time.perf_counter()
        result = await self._bank.authorize(request)
        bank_latency_ms = round((time.perf_counter() - started) * 1000)

        payment = Payment(
            id=uuid4(),
            status=PaymentStatus.AUTHORIZED if result.authorized else PaymentStatus.DECLINED,
            card_last_four=request.card_number[-CARD_LAST_FOUR_LENGTH:],
            expiry_month=request.expiry_month,
            expiry_year=request.expiry_year,
            currency=request.currency,
            amount=request.amount,
            authorization_code=result.authorization_code,
        )
        await self._repository.save(payment)
        logger.info(
            "payment processed",
            extra={
                "payment_id": str(payment.id),
                "status": payment.status.value,
                "bank_latency_ms": bank_latency_ms,
            },
        )
        return payment

    async def get(self, payment_id: UUID) -> Payment:
        """Return a previously processed payment.

        Raises:
            PaymentNotFoundError: no payment has this id.
        """
        payment = await self._repository.get(payment_id)
        if payment is None:
            raise PaymentNotFoundError(str(payment_id))
        return payment
