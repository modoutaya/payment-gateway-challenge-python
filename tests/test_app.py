from fastapi.testclient import TestClient

from payment_gateway_api.app import create_app
from tests.fakes import FakeBank


def test_on_shutdown_callbacks_run_in_order_when_the_app_stops() -> None:
    calls: list[str] = []

    async def close_first() -> None:
        calls.append("first")

    async def close_second() -> None:
        calls.append("second")

    with TestClient(create_app(bank=FakeBank(), on_shutdown=[close_first, close_second])):
        assert calls == []

    assert calls == ["first", "second"]
