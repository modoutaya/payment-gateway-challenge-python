from typing import Final

import httpx2
from pydantic import BaseModel, ConfigDict, ValidationError

from payment_gateway_api.core.domain.authorization import AuthorizationRequest, AuthorizationResult
from payment_gateway_api.core.domain.errors import AcquiringBankError

PAYMENTS_PATH: Final = "/payments"


class _SimulatorResponse(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True)

    authorized: bool
    authorization_code: str


class SimulatorBankClient:
    """AcquiringBank backed by the bank simulator's HTTP API."""

    def __init__(self, http_client: httpx2.AsyncClient) -> None:
        self._http = http_client

    async def authorize(self, request: AuthorizationRequest) -> AuthorizationResult:
        payload = {
            "card_number": request.card_number,
            "expiry_date": f"{request.expiry_month:02d}/{request.expiry_year}",
            "currency": request.currency.value,
            "amount": request.amount,
            "cvv": request.cvv,
        }
        try:
            response = await self._http.post(PAYMENTS_PATH, json=payload)
        except httpx2.HTTPError as error:
            raise AcquiringBankError(f"bank unreachable: {type(error).__name__}") from error

        # Requests are validated before being sent, so any status other than
        # 200 (503, but also 400) means the bank cannot be trusted for this payment.
        if response.status_code != httpx2.codes.OK:
            raise AcquiringBankError(f"bank answered HTTP {response.status_code}")

        try:
            body = _SimulatorResponse.model_validate_json(response.content)
        except ValidationError as error:
            raise AcquiringBankError("unreadable bank response") from error

        if body.authorized and not body.authorization_code:
            raise AcquiringBankError("authorized without an authorization code")
        return AuthorizationResult(
            authorized=body.authorized,
            authorization_code=body.authorization_code if body.authorized else None,
        )
