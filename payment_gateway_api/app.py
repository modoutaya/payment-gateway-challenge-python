from collections.abc import AsyncGenerator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime

from fastapi import FastAPI

from payment_gateway_api.adapters.in_memory_repository import InMemoryPaymentRepository
from payment_gateway_api.api.errors import register_error_handlers
from payment_gateway_api.api.middleware import register_request_context
from payment_gateway_api.api.routes import create_payments_router
from payment_gateway_api.core.ports import AcquiringBank
from payment_gateway_api.core.service import PaymentService


def create_app(
    *,
    bank: AcquiringBank,
    on_shutdown: Sequence[Callable[[], Awaitable[None]]] = (),
) -> FastAPI:
    """Build a new, independent application.

    Args:
        bank: the acquiring bank to use.
        on_shutdown: called in order when the application stops, e.g. to close
            the bank's HTTP client.
    """
    service = PaymentService(bank=bank, repository=InMemoryPaymentRepository(), today=_utc_today)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
        yield
        for close in on_shutdown:
            await close()

    app = FastAPI(title="Payment Gateway API", lifespan=lifespan)

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Liveness: the process answers. The bank is not checked."""
        return {"status": "ok"}

    register_request_context(app)
    register_error_handlers(app)
    app.include_router(create_payments_router(service))
    return app


def _utc_today() -> date:
    # UTC, not the server's local time zone, so that the expiry check does not
    # depend on where the server runs.
    return datetime.now(UTC).date()
