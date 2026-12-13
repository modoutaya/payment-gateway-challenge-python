from uuid import UUID

from fastapi import APIRouter, status

from payment_gateway_api.api.schemas import (
    ErrorResponse,
    PaymentResponse,
    ProcessPaymentRequest,
    RejectedResponse,
)
from payment_gateway_api.core.domain.errors import PaymentNotFoundError
from payment_gateway_api.core.service import PaymentService


def create_payments_router(service: PaymentService) -> APIRouter:
    router = APIRouter(prefix="/payments", tags=["payments"])

    @router.post(
        "",
        status_code=status.HTTP_201_CREATED,
        responses={
            status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": RejectedResponse},
            status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        },
    )
    async def process_payment(body: ProcessPaymentRequest) -> PaymentResponse:
        """Send the payment to the acquiring bank; the result is Authorized or Declined."""
        payment = await service.process(body.to_domain())
        return PaymentResponse.from_domain(payment)

    @router.get(
        "/{payment_id}",
        responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
    )
    async def get_payment(payment_id: str) -> PaymentResponse:
        """Return a payment processed earlier. An unknown or malformed id gives 404."""
        # Typed str, not UUID: FastAPI would answer 422 Rejected for a malformed
        # id, but an id that is not a UUID simply matches no payment.
        try:
            parsed_id = UUID(payment_id)
        except ValueError:
            raise PaymentNotFoundError(payment_id) from None
        payment = await service.get(parsed_id)
        return PaymentResponse.from_domain(payment)

    return router
