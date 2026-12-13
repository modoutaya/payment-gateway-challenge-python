import pytest

from payment_gateway_api.core.domain.authorization import (
    CARD_NUMBER_MAX_LENGTH,
    CARD_NUMBER_MIN_LENGTH,
)
from tests.factories import make_authorization_request


def test_authorization_request_repr_hides_card_number_and_cvv() -> None:
    request = make_authorization_request(card_number="2222405343248877", cvv="987")

    text = repr(request)

    assert "2222405343248877" not in text
    assert "987" not in text


@pytest.mark.parametrize(
    "card_number", ["4" * CARD_NUMBER_MIN_LENGTH, "4" * CARD_NUMBER_MAX_LENGTH]
)
def test_card_number_length_bounds_are_accepted(card_number: str) -> None:
    assert make_authorization_request(card_number=card_number).card_number == card_number


@pytest.mark.parametrize(
    "card_number",
    [
        "4" * (CARD_NUMBER_MIN_LENGTH - 1),
        "4" * (CARD_NUMBER_MAX_LENGTH + 1),
        "222240534324887a",
    ],
)
def test_invalid_card_number_is_refused(card_number: str) -> None:
    with pytest.raises(ValueError, match="card_number must be") as raised:
        make_authorization_request(card_number=card_number)

    assert card_number not in str(raised.value)


@pytest.mark.parametrize("cvv", ["123", "1234"])
def test_cvv_length_bounds_are_accepted(cvv: str) -> None:
    assert make_authorization_request(cvv=cvv).cvv == cvv


@pytest.mark.parametrize("cvv", ["12", "12345", "12a"])
def test_invalid_cvv_is_refused(cvv: str) -> None:
    with pytest.raises(ValueError, match="cvv must be"):
        make_authorization_request(cvv=cvv)


@pytest.mark.parametrize("expiry_month", [0, 13])
def test_invalid_expiry_month_is_refused(expiry_month: int) -> None:
    with pytest.raises(ValueError, match="between 1 and 12"):
        make_authorization_request(expiry_month=expiry_month)


@pytest.mark.parametrize("amount", [0, -1])
def test_non_positive_amount_is_refused(amount: int) -> None:
    with pytest.raises(ValueError, match="positive integer"):
        make_authorization_request(amount=amount)
