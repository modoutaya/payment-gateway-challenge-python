from uuid import uuid4

import pytest

from payment_gateway_api.adapters.in_memory_repository import InMemoryPaymentRepository
from payment_gateway_api.core.ports import PaymentRepository
from tests.factories import make_payment

pytestmark = pytest.mark.anyio


@pytest.fixture
def repository() -> PaymentRepository:
    return InMemoryPaymentRepository()


async def test_get_returns_saved_payment(repository: PaymentRepository) -> None:
    payment = make_payment()

    await repository.save(payment)

    assert await repository.get(payment.id) == payment


async def test_get_unknown_id_returns_none(repository: PaymentRepository) -> None:
    assert await repository.get(uuid4()) is None


async def test_save_refuses_to_overwrite_an_existing_payment(
    repository: PaymentRepository,
) -> None:
    payment = make_payment()
    await repository.save(payment)

    with pytest.raises(ValueError, match="already exists"):
        await repository.save(make_payment(id=payment.id, amount=1))

    assert await repository.get(payment.id) == payment


async def test_instances_do_not_share_storage() -> None:
    payment = make_payment()
    await InMemoryPaymentRepository().save(payment)

    assert await InMemoryPaymentRepository().get(payment.id) is None
