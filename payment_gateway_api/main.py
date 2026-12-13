"""Production entry point for uvicorn: settings come from the environment.

Tests never import this module; they call `create_app` with a fake bank.
"""

import httpx2

from payment_gateway_api.adapters.simulator_bank import SimulatorBankClient
from payment_gateway_api.app import create_app
from payment_gateway_api.config import Settings
from payment_gateway_api.logs import configure_logging

configure_logging()
settings = Settings()
bank_http_client = httpx2.AsyncClient(
    base_url=str(settings.bank_base_url), timeout=settings.bank_timeout_seconds
)

app = create_app(
    bank=SimulatorBankClient(bank_http_client),
    on_shutdown=[bank_http_client.aclose],
)
