from datetime import date
from uuid import uuid4

import pytest

from payment_gateway_api.core.domain.errors import (
    AcquiringBankError,
    PaymentNotFoundError,
    PaymentRejectedError,
    RejectionReason,
)
from payment_gateway_api.core.domain.models import Currency, PaymentStatus
from payment_gateway_api.core.service import PaymentService
from tests.factories import make_authorization_request
from tests.fakes import AUTH_CODE, DECLINED, FakeBank, RecordingPaymentRepository

pytestmark = pytest.mark.anyio

TODAY = date(2026, 12, 12)


def make_service(bank: FakeBank, repository: RecordingPaymentRepository) -> PaymentService:
    return PaymentService(bank=bank, repository=repository, today=lambda: TODAY)


async def test_authorized_payment_is_stored_and_returned() -> None:
    bank, repository = FakeBank(), RecordingPaymentRepository()
    request = make_authorization_request()

    payment = await make_service(bank, repository).process(request)

    assert payment.status is PaymentStatus.AUTHORIZED
    assert payment.authorization_code == AUTH_CODE
    assert payment.card_last_four == "8877"
    assert (payment.expiry_month, payment.expiry_year) == (4, 2030)
    assert (payment.currency, payment.amount) == (Currency.GBP, 1050)
    assert bank.requests == [request]
    assert repository.saved == [payment]


async def test_declined_payment_is_stored_and_returned() -> None:
    repository = RecordingPaymentRepository()

    payment = await make_service(FakeBank(DECLINED), repository).process(
        make_authorization_request()
    )

    assert payment.status is PaymentStatus.DECLINED
    assert payment.authorization_code is None
    assert repository.saved == [payment]


async def test_expired_card_is_rejected_without_calling_the_bank() -> None:
    bank, repository = FakeBank(), RecordingPaymentRepository()

    with pytest.raises(PaymentRejectedError) as raised:
        await make_service(bank, repository).process(
            make_authorization_request(expiry_month=11, expiry_year=2026)
        )

    assert raised.value.reasons == (RejectionReason("expiry_year", "the card has expired"),)
    assert bank.requests == []
    assert repository.saved == []


async def test_bank_error_propagates_and_nothing_is_stored() -> None:
    repository = RecordingPaymentRepository()
    bank = FakeBank(AcquiringBankError("bank answered HTTP 503"))

    with pytest.raises(AcquiringBankError):
        await make_service(bank, repository).process(make_authorization_request())

    assert repository.saved == []


async def test_stored_payment_never_contains_the_full_card_number_or_cvv() -> None:
    request = make_authorization_request(card_number="4111111111111111", cvv="987")

    payment = await make_service(FakeBank(), RecordingPaymentRepository()).process(request)

    assert "4111111111111111" not in repr(payment)
    assert "987" not in repr(payment)


async def test_get_unknown_payment_raises_not_found() -> None:
    service = make_service(FakeBank(), RecordingPaymentRepository())
    unknown_id = uuid4()

    with pytest.raises(PaymentNotFoundError) as raised:
        await service.get(unknown_id)

    assert raised.value.payment_id == str(unknown_id)
