from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.app import create_app
from tests.fakes import FakeBank


@pytest.fixture
def bank() -> FakeBank:
    return FakeBank()


@pytest.fixture
def client(bank: FakeBank) -> Iterator[TestClient]:
    # The context manager runs the app's startup and shutdown (lifespan).
    with TestClient(create_app(bank=bank)) as test_client:
        yield test_client
