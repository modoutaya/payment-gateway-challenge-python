from payment_gateway_api.adapters.in_memory_repository import InMemoryPaymentRepository
from payment_gateway_api.core.domain.authorization import AuthorizationRequest, AuthorizationResult
from payment_gateway_api.core.domain.errors import AcquiringBankError
from payment_gateway_api.core.domain.models import Payment

AUTH_CODE = "0bb07405-6d44-4b50-a14f-7ae0beff13ad"
AUTHORIZED = AuthorizationResult(authorized=True, authorization_code=AUTH_CODE)
DECLINED = AuthorizationResult(authorized=False, authorization_code=None)


class FakeBank:
    """AcquiringBank that returns `outcome` (or raises it) and records each request."""

    def __init__(self, outcome: AuthorizationResult | AcquiringBankError = AUTHORIZED) -> None:
        self._outcome = outcome
        self.requests: list[AuthorizationRequest] = []

    async def authorize(self, request: AuthorizationRequest) -> AuthorizationResult:
        self.requests.append(request)
        if isinstance(self._outcome, AcquiringBankError):
            raise self._outcome
        return self._outcome


class RecordingPaymentRepository(InMemoryPaymentRepository):
    """InMemoryPaymentRepository that also lists every saved payment, in order."""

    def __init__(self) -> None:
        super().__init__()
        self.saved: list[Payment] = []

    async def save(self, payment: Payment) -> None:
        await super().save(payment)
        self.saved.append(payment)
