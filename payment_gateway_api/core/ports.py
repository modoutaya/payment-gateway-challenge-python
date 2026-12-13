"""Interfaces the payment service depends on; implementations live in `adapters`."""

from typing import Protocol
from uuid import UUID

from payment_gateway_api.core.domain.authorization import AuthorizationRequest, AuthorizationResult
from payment_gateway_api.core.domain.models import Payment


class PaymentRepository(Protocol):
    # Async so that a real database driver can replace the in-memory one
    # without changing this interface or its callers.

    async def save(self, payment: Payment) -> None:
        """Store a new payment.

        Raises:
            ValueError: a payment with the same id is already stored; stored
                payments are never overwritten.
        """

    async def get(self, payment_id: UUID) -> Payment | None:
        """Return the payment with this id, or None if no such payment exists."""


class AcquiringBank(Protocol):
    async def authorize(self, request: AuthorizationRequest) -> AuthorizationResult:
        """Ask the bank to authorize the payment. Never retries.

        Raises:
            AcquiringBankError: no usable answer from the bank.
        """
