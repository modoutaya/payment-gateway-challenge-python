from uuid import UUID

from payment_gateway_api.core.domain.models import Payment


class InMemoryPaymentRepository:
    """PaymentRepository kept in process memory.

    Data is lost on restart and is not shared between instances or between
    server worker processes
    """

    def __init__(self) -> None:
        self._payments: dict[UUID, Payment] = {}

    async def save(self, payment: Payment) -> None:
        if payment.id in self._payments:
            raise ValueError(f"payment {payment.id} already exists")
        self._payments[payment.id] = payment

    async def get(self, payment_id: UUID) -> Payment | None:
        return self._payments.get(payment_id)
