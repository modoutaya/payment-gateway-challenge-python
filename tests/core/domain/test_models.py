import pytest

from payment_gateway_api.core.domain.models import CARD_LAST_FOUR_LENGTH, PaymentStatus
from tests.factories import make_payment


@pytest.mark.parametrize("last_four", ["887", "88770", "88a7"])
def test_card_last_four_must_be_four_digits(last_four: str) -> None:
    with pytest.raises(ValueError, match=f"{CARD_LAST_FOUR_LENGTH} digits"):
        make_payment(card_last_four=last_four)


def test_authorized_payment_requires_authorization_code() -> None:
    with pytest.raises(ValueError, match="requires an authorization code"):
        make_payment(status=PaymentStatus.AUTHORIZED, authorization_code=None)


def test_declined_payment_has_no_authorization_code() -> None:
    with pytest.raises(ValueError, match="has no authorization code"):
        make_payment(status=PaymentStatus.DECLINED, authorization_code="abc")
