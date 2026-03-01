import pytest
from datetime import datetime
from pydantic import ValidationError
from payment_gateway_api.models import PaymentRequest, PaymentResponse, PaymentStatus, BankRequest, BankResponse, PaymentRecord


class TestPaymentRequest:
    def test_valid_request(self):
        request = PaymentRequest(
            card_number="4111111111111111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1000,
            cvv="123",
        )
        assert request.card_number == "4111111111111111"
        assert request.expiry_month == 12
        assert request.expiry_year == datetime.now().year + 1
        assert request.currency == "GBP"
        assert request.amount == 1000
        assert request.cvv == "123"

    @pytest.mark.parametrize("card_number", ["123", "12345678901234567890", "4111-1111-1111-1111", "abc"])
    def test_invalid_card_number(self, card_number):
        with pytest.raises(ValidationError):
            PaymentRequest(
                card_number=card_number,
                expiry_month=12,
                expiry_year=datetime.now().year + 1,
                currency="GBP",
                amount=1000,
                cvv="123",
            )

    def test_valid_card_number_lengths(self):
        PaymentRequest(
            card_number="12345678901234",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1000,
            cvv="123",
        )
        PaymentRequest(
            card_number="1234567890123456789",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1000,
            cvv="123",
        )

    @pytest.mark.parametrize("month", [0, 13, -1])
    def test_invalid_expiry_month(self, month):
        with pytest.raises(ValidationError):
            PaymentRequest(
                card_number="4111111111111111",
                expiry_month=month,
                expiry_year=datetime.now().year + 1,
                currency="GBP",
                amount=1000,
                cvv="123",
            )

    def test_expired_card(self):
        with pytest.raises(ValidationError):
            PaymentRequest(
                card_number="4111111111111111",
                expiry_month=1,
                expiry_year=datetime.now().year - 1,
                currency="GBP",
                amount=1000,
                cvv="123",
            )

    def test_current_month_expiry(self):
        current_date = datetime.now()
        PaymentRequest(
            card_number="4111111111111111",
            expiry_month=current_date.month,
            expiry_year=current_date.year,
            currency="GBP",
            amount=1000,
            cvv="123",
        )

    def test_previous_month_current_year_expiry(self):
        current_date = datetime.now()
        previous_month = current_date.month - 1 if current_date.month > 1 else 12
        previous_month_year = current_date.year if current_date.month > 1 else current_date.year - 1
        with pytest.raises(ValidationError):
            PaymentRequest(
                card_number="4111111111111111",
                expiry_month=previous_month,
                expiry_year=previous_month_year,
                currency="GBP",
                amount=1000,
                cvv="123",
            )

    @pytest.mark.parametrize("currency", ["GBP", "USD", "EUR"])
    def test_valid_currencies(self, currency):
        request = PaymentRequest(
            card_number="4111111111111111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency=currency,
            amount=1000,
            cvv="123",
        )
        assert request.currency == currency.upper()

    @pytest.mark.parametrize("currency", ["JPY", "CAD", "AUD", "XYZ"])
    def test_invalid_currencies(self, currency):
        with pytest.raises(ValidationError):
            PaymentRequest(
                card_number="4111111111111111",
                expiry_month=12,
                expiry_year=datetime.now().year + 1,
                currency=currency,
                amount=1000,
                cvv="123",
            )

    @pytest.mark.parametrize("amount", [0, -100, -1])
    def test_invalid_amount(self, amount):
        with pytest.raises(ValidationError):
            PaymentRequest(
                card_number="4111111111111111",
                expiry_month=12,
                expiry_year=datetime.now().year + 1,
                currency="GBP",
                amount=amount,
                cvv="123",
            )

    def test_valid_amount(self):
        request = PaymentRequest(
            card_number="4111111111111111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1,
            cvv="123",
        )
        assert request.amount == 1

    @pytest.mark.parametrize("cvv", ["12", "12345", "abc", "12a"])
    def test_invalid_cvv(self, cvv):
        with pytest.raises(ValidationError):
            PaymentRequest(
                card_number="4111111111111111",
                expiry_month=12,
                expiry_year=datetime.now().year + 1,
                currency="GBP",
                amount=1000,
                cvv=cvv,
            )

    @pytest.mark.parametrize("cvv", ["123", "1234"])
    def test_valid_cvv(self, cvv):
        request = PaymentRequest(
            card_number="4111111111111111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1000,
            cvv=cvv,
        )
        assert request.cvv == cvv


class TestPaymentResponse:
    def test_valid_response(self):
        response = PaymentResponse(
            id="test-id-123",
            status=PaymentStatus.AUTHORIZED,
            last_four_card_digits="1111",
            expiry_month=12,
            expiry_year=2025,
            currency="GBP",
            amount=1000,
        )
        assert response.id == "test-id-123"
        assert response.status == PaymentStatus.AUTHORIZED
        assert response.last_four_card_digits == "1111"
        assert response.expiry_month == 12
        assert response.expiry_year == 2025
        assert response.currency == "GBP"
        assert response.amount == 1000

    def test_status_values(self):
        for status in PaymentStatus:
            response = PaymentResponse(
                id="test-id",
                status=status,
                last_four_card_digits="1111",
                expiry_month=12,
                expiry_year=2025,
                currency="GBP",
                amount=1000,
            )
            assert response.status == status


class TestBankRequest:
    def test_valid_bank_request(self):
        request = BankRequest(
            card_number="4111111111111111",
            expiry_date="12/2025",
            currency="GBP",
            amount=1000,
            cvv="123",
        )
        assert request.card_number == "4111111111111111"
        assert request.expiry_date == "12/2025"
        assert request.currency == "GBP"
        assert request.amount == 1000
        assert request.cvv == "123"

    def test_expiry_date_format(self):
        BankRequest(
            card_number="4111111111111111",
            expiry_date="01/2025",
            currency="GBP",
            amount=1000,
            cvv="123",
        )
        BankRequest(
            card_number="4111111111111111",
            expiry_date="12/2030",
            currency="GBP",
            amount=1000,
            cvv="123",
        )


class TestBankResponse:
    def test_authorized_response(self):
        response = BankResponse(
            authorized=True,
            authorization_code="auth-123",
        )
        assert response.authorized is True
        assert response.authorization_code == "auth-123"

    def test_declined_response(self):
        response = BankResponse(
            authorized=False,
            authorization_code="",
        )
        assert response.authorized is False
        assert response.authorization_code == ""

    def test_empty_authorization_code(self):
        response = BankResponse(authorized=True, authorization_code="")
        assert response.authorization_code == ""


class TestPaymentRecord:
    def test_valid_record(self):
        record = PaymentRecord(
            id="test-id",
            card_number="4111111111111111",
            last_four_digits="1111",
            expiry_month=12,
            expiry_year=2025,
            currency="GBP",
            amount=1000,
            cvv="123",
            status=PaymentStatus.AUTHORIZED,
            authorization_code="auth-123",
        )
        assert record.id == "test-id"
        assert record.card_number == "4111111111111111"
        assert record.last_four_digits == "1111"
        assert record.expiry_month == 12
        assert record.expiry_year == 2025
        assert record.currency == "GBP"
        assert record.amount == 1000
        assert record.cvv == "123"
        assert record.status == PaymentStatus.AUTHORIZED
        assert record.authorization_code == "auth-123"
        assert record.created_at is not None

    def test_default_values(self):
        record = PaymentRecord(
            id="test-id",
            card_number="4111111111111111",
            last_four_digits="1111",
            expiry_month=12,
            expiry_year=2025,
            currency="GBP",
            amount=1000,
            cvv="123",
            status=PaymentStatus.DECLINED,
        )
        assert record.authorization_code is None
        assert record.created_at is not None