import logging
from collections.abc import Awaitable, Callable
from typing import Final
from uuid import uuid4

from fastapi import FastAPI, Request, Response

from payment_gateway_api.logs import request_id_var

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER: Final = "X-Request-ID"


def register_request_context(app: FastAPI) -> None:
    """Tag each request with a new id, return it in X-Request-ID, and log the request.

    The id is always generated here; an X-Request-ID sent by the client is ignored.
    """

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = str(uuid4())
        token = request_id_var.set(request_id)
        try:
            response = await call_next(request)
            logger.info(
                "request handled",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                },
            )
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            request_id_var.reset(token)
