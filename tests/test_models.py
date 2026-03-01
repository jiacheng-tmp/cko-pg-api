import pytest
import uuid
from datetime import datetime
from pydantic import ValidationError
from payment_gateway_api.models import PaymentStatus, BankRequest, BankResponse, PaymentRecord, CardDetails, PaymentRequest, PaymentResponse


@pytest.mark.unit
class TestCardDetails:
    def _create_card_details(self, **kwargs):
        defaults = {
            "card_number": "4111111111111111",
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
            "cvv": "123",
        }
        defaults.update(kwargs)
        return CardDetails(**defaults)

    def test_valid_card_details(self):
        card = self._create_card_details()
        assert card.card_number == "4111111111111111"
        assert card.expiry_month == 12
        assert card.expiry_year == datetime.now().year + 1
        assert card.cvv == "123"

    @pytest.mark.parametrize("card_number", ["123", "12345678901234567890", "4111-1111-1111-1111", "abc"])
    def test_invalid_card_number(self, card_number):
        with pytest.raises(ValidationError):
            self._create_card_details(card_number=card_number)

    def test_valid_card_number_lengths(self):
        self._create_card_details(card_number="12345678901234")
        self._create_card_details(card_number="1234567890123456789")

    @pytest.mark.parametrize("month", [0, 13, -1])
    def test_invalid_expiry_month(self, month):
        with pytest.raises(ValidationError):
            self._create_card_details(expiry_month=month)

    def test_expired_card(self):
        with pytest.raises(ValidationError):
            self._create_card_details(expiry_month=1, expiry_year=datetime.now().year - 1)

    def test_current_month_expiry(self):
        current_date = datetime.now()
        self._create_card_details(expiry_month=current_date.month, expiry_year=current_date.year)

    def test_previous_month_current_year_expiry(self):
        current_date = datetime.now()
        previous_month = current_date.month - 1 if current_date.month > 1 else 12
        previous_month_year = current_date.year if current_date.month > 1 else current_date.year - 1
        with pytest.raises(ValidationError):
            CardDetails(
                card_number="4111111111111111",
                expiry_month=previous_month,
                expiry_year=previous_month_year,
                cvv="123",
            )

    @pytest.mark.parametrize("cvv", ["12", "12345", "abc", "12a"])
    def test_invalid_cvv(self, cvv):
        with pytest.raises(ValidationError):
            self._create_card_details(cvv=cvv)

    @pytest.mark.parametrize("cvv", ["123", "1234"])
    def test_valid_cvv(self, cvv):
        card = self._create_card_details(cvv=cvv)
        assert card.cvv == cvv






@pytest.mark.unit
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


@pytest.mark.unit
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


@pytest.mark.unit
class TestPaymentRequest:
    def _create_payment_request(self, **kwargs):
        defaults = {
            "payment_id": str(uuid.uuid4()),
            "card_number": "4111111111111111",
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
            "currency": "GBP",
            "amount": 1000,
            "cvv": "123",
        }
        defaults.update(kwargs)
        return PaymentRequest(**defaults)

    def test_valid_request(self):
        request = self._create_payment_request()
        assert request.payment_id is not None
        assert request.card_number == "4111111111111111"
        assert request.expiry_month == 12
        assert request.expiry_year == datetime.now().year + 1
        assert request.currency == "GBP"
        assert request.amount == 1000
        assert request.cvv == "123"

    def test_payment_id_uuid_validation(self):
        with pytest.raises(ValidationError):
            self._create_payment_request(payment_id="not-a-uuid")
        valid_uuid = "12345678-1234-1234-1234-123456789012"
        request = self._create_payment_request(payment_id=valid_uuid)
        assert request.payment_id == valid_uuid

    def test_card_number_validation(self):
        with pytest.raises(ValidationError):
            self._create_payment_request(card_number="123")
        with pytest.raises(ValidationError):
            self._create_payment_request(card_number="12345678901234567890")
        with pytest.raises(ValidationError):
            self._create_payment_request(card_number="abc")

    def test_expiry_month_validation(self):
        with pytest.raises(ValidationError):
            self._create_payment_request(expiry_month=0)
        with pytest.raises(ValidationError):
            self._create_payment_request(expiry_month=13)

    def test_expiry_year_validation(self):
        with pytest.raises(ValidationError):
            self._create_payment_request(expiry_year=datetime.now().year - 1)

    def test_cvv_validation(self):
        with pytest.raises(ValidationError):
            self._create_payment_request(cvv="12")
        with pytest.raises(ValidationError):
            self._create_payment_request(cvv="12345")
        with pytest.raises(ValidationError):
            self._create_payment_request(cvv="abc")

    def test_currency_validation(self):
        with pytest.raises(ValidationError):
            self._create_payment_request(currency="JPY")
        with pytest.raises(ValidationError):
            self._create_payment_request(currency="XYZ")

    def test_amount_validation(self):
        with pytest.raises(ValidationError):
            self._create_payment_request(amount=0)
        with pytest.raises(ValidationError):
            self._create_payment_request(amount=-100)


@pytest.mark.unit
class TestPaymentResponse:
    def test_valid_response(self):
        response = PaymentResponse(
            id=str(uuid.uuid4()),
            status=PaymentStatus.AUTHORIZED,
            last_four_card_digits="1111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1000,
        )
        assert response.id is not None
        assert response.status == PaymentStatus.AUTHORIZED
        assert response.last_four_card_digits == "1111"
        assert response.expiry_month == 12
        assert response.expiry_year == datetime.now().year + 1
        assert response.currency == "GBP"
        assert response.amount == 1000

    def test_declined_response(self):
        response = PaymentResponse(
            id=str(uuid.uuid4()),
            status=PaymentStatus.DECLINED,
            last_four_card_digits="1111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1000,
        )
        assert response.status == PaymentStatus.DECLINED

    def test_rejected_response(self):
        response = PaymentResponse(
            id=str(uuid.uuid4()),
            status=PaymentStatus.REJECTED,
            last_four_card_digits="1111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1000,
        )
        assert response.status == PaymentStatus.REJECTED


@pytest.mark.unit
class TestPaymentRecord:
    def test_valid_record(self):
        card_details = CardDetails(
            card_number="4111111111111111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            cvv="123",
        )
        record = PaymentRecord(
            id="test-id",
            amount=1000,
            currency="GBP",
            card_details=card_details,
            status=PaymentStatus.AUTHORIZED.value,
            last_four_card_digits="1111",
            authorization_code="auth-123",
            bank_error=None,
        )
        assert record.id == "test-id"
        assert record.amount == 1000
        assert record.currency == "GBP"
        assert record.card_details == card_details
        assert record.status == PaymentStatus.AUTHORIZED.value
        assert record.last_four_card_digits == "1111"
        assert record.authorization_code == "auth-123"
        assert record.bank_error is None
        assert record.created_at is not None
        assert record.updated_at is not None

    def test_default_values(self):
        card_details = CardDetails(
            card_number="4111111111111111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            cvv="123",
        )
        record = PaymentRecord(
            id="test-id",
            amount=1000,
            currency="GBP",
            card_details=card_details,
            status=PaymentStatus.AUTHORIZED.value,
            last_four_card_digits="1111",
        )
        assert record.authorization_code is None
        assert record.bank_error is None
        assert record.created_at is not None
        assert record.updated_at is not None