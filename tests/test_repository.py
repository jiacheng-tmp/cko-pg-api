import pytest
import uuid
from datetime import datetime
from payment_gateway_api.models import PaymentRecord, PaymentStatus, CardDetails
from payment_gateway_api.repository import PaymentRepository
from payment_gateway_api.exceptions import PaymentNotFoundError


@pytest.mark.unit
class TestPaymentRepository:
    def setup_method(self):
        self.repository = PaymentRepository()

    def _create_test_record(self, **kwargs):
        defaults = {
            "id": "test-id",
            "card_details": CardDetails(
                card_number="4111111111111111",
                expiry_month=12,
                expiry_year=datetime.now().year + 1,
                cvv="123",
            ),
            "currency": "GBP",
            "amount": 1000,
            "status": PaymentStatus.AUTHORIZED.value,
            "last_four_card_digits": "1111",
        }
        defaults.update(kwargs)
        return PaymentRecord(**defaults)

    def test_create_payment(self):
        record = self._create_test_record(id="test-id")
        result = self.repository.create(record)
        assert result.id == "test-id"
        assert self.repository.count() == 1

    def test_create_payment_generates_id(self):
        record = self._create_test_record(id="")
        with pytest.raises(ValueError, match="Payment ID cannot be empty"):
            self.repository.create(record)

    def test_get_payment(self):
        record = self._create_test_record(id="test-id")
        self.repository.create(record)
        result = self.repository.get("test-id")
        assert result.id == "test-id"
        assert result.card_details.card_number == "4111111111111111"
        assert result.status == PaymentStatus.AUTHORIZED.value

    def test_get_nonexistent_payment(self):
        with pytest.raises(PaymentNotFoundError):
            self.repository.get("nonexistent-id")

    def test_duplicate_payment_id(self):
        record = self._create_test_record(id="test-id")
        self.repository.create(record)
        with pytest.raises(ValueError):
            self.repository.create(record)

    def test_exists(self):
        record = self._create_test_record(id="test-id")
        self.repository.create(record)
        assert self.repository.exists("test-id") is True
        assert self.repository.exists("nonexistent-id") is False

    def test_count(self):
        assert self.repository.count() == 0
        record1 = self._create_test_record(id="id1")
        self.repository.create(record1)
        assert self.repository.count() == 1
        record2 = self._create_test_record(
            id="id2",
            card_details=CardDetails(
                card_number="4222222222222222",
                expiry_month=6,
                expiry_year=datetime.now().year + 1,
                cvv="456",
            ),
            currency="USD",
            amount=2000,
            status=PaymentStatus.DECLINED.value,
            last_four_card_digits="2222",
        )
        self.repository.create(record2)
        assert self.repository.count() == 2

    def test_clear(self):
        record = self._create_test_record(id="test-id")
        self.repository.create(record)
        assert self.repository.count() == 1
        self.repository.clear()
        assert self.repository.count() == 0
        assert not self.repository.exists("test-id")