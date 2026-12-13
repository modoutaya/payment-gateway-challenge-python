"""Translates domain and validation errors into HTTP responses, in one place."""

import logging
from collections.abc import Sequence

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from payment_gateway_api.api.schemas import ErrorResponse, RejectedResponse, RejectionDetail
from payment_gateway_api.core.domain.errors import (
    AcquiringBankError,
    PaymentNotFoundError,
    PaymentRejectedError,
)

logger = logging.getLogger(__name__)

# The gateway stores nothing, but after a timeout or an unreadable reply the bank
# may still have authorized the payment: never tell the merchant it did not happen.
BANK_ERROR_MESSAGE = (
    "The payment outcome could not be confirmed: the bank may have authorized it. "
    "Do not retry automatically; contact support with the X-Request-ID of this response."
)
PAYMENT_NOT_FOUND_MESSAGE = "Payment not found"


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def on_invalid_request(_request: Request, error: RequestValidationError) -> JSONResponse:
        # Built from `loc` and `msg` only: FastAPI's default body also returns
        # `input`, the value received, which can be the card number or the CVV.
        details = [
            RejectionDetail(field=_field_name(detail["loc"]), message=detail["msg"])
            for detail in error.errors()
        ]
        return _rejected(details)

    @app.exception_handler(PaymentRejectedError)
    async def on_rejected(_request: Request, error: PaymentRejectedError) -> JSONResponse:
        details = [
            RejectionDetail(field=reason.field, message=reason.message) for reason in error.reasons
        ]
        return _rejected(details)

    @app.exception_handler(AcquiringBankError)
    async def on_bank_error(_request: Request, error: AcquiringBankError) -> JSONResponse:
        logger.warning("acquiring bank error: %s", error)
        return _error(status.HTTP_502_BAD_GATEWAY, BANK_ERROR_MESSAGE)

    @app.exception_handler(PaymentNotFoundError)
    async def on_not_found(_request: Request, _exception: PaymentNotFoundError) -> JSONResponse:
        return _error(status.HTTP_404_NOT_FOUND, PAYMENT_NOT_FOUND_MESSAGE)


def _error(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(ErrorResponse(message=message).model_dump(), status_code=status_code)


def _rejected(details: list[RejectionDetail]) -> JSONResponse:
    # Field names only, never the values received.
    logger.info("request rejected", extra={"fields": [detail.field for detail in details]})
    return JSONResponse(
        RejectedResponse(errors=details).model_dump(),
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


def _field_name(location: Sequence[str | int]) -> str:
    # ("body", "cvv") -> "cvv". The location is just ("body",) when the body is
    # missing or not an object, and ("body", 35) when the JSON is malformed at
    # character 35: the whole body is then reported.
    names = [part for part in location[1:] if isinstance(part, str)]
    return ".".join(names) or str(location[0])
