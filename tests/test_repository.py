import pytest
from payment_gateway_api.models import PaymentRecord, PaymentStatus
from payment_gateway_api.repository import PaymentRepository
from payment_gateway_api.exceptions import PaymentNotFoundError


class TestPaymentRepository:
    def setup_method(self):
        self.repository = PaymentRepository()

    def test_create_payment(self):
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
        )
        result = self.repository.create(record)
        assert result.id == "test-id"
        assert self.repository.count() == 1

    def test_create_payment_generates_id(self):
        record = PaymentRecord(
            id="",
            card_number="4111111111111111",
            last_four_digits="1111",
            expiry_month=12,
            expiry_year=2025,
            currency="GBP",
            amount=1000,
            cvv="123",
            status=PaymentStatus.AUTHORIZED,
        )
        result = self.repository.create(record)
        assert result.id != ""
        assert len(result.id) > 0

    def test_get_payment(self):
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
        )
        self.repository.create(record)
        result = self.repository.get("test-id")
        assert result.id == "test-id"
        assert result.card_number == "4111111111111111"
        assert result.status == PaymentStatus.AUTHORIZED

    def test_get_nonexistent_payment(self):
        with pytest.raises(PaymentNotFoundError):
            self.repository.get("nonexistent-id")

    def test_update_status(self):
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
        )
        self.repository.create(record)
        updated = self.repository.update_status("test-id", PaymentStatus.DECLINED, "auth-code")
        assert updated.status == PaymentStatus.DECLINED
        assert updated.authorization_code == "auth-code"
        stored = self.repository.get("test-id")
        assert stored.status == PaymentStatus.DECLINED
        assert stored.authorization_code == "auth-code"

    def test_update_status_nonexistent(self):
        with pytest.raises(PaymentNotFoundError):
            self.repository.update_status("nonexistent-id", PaymentStatus.DECLINED)

    def test_exists(self):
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
        )
        self.repository.create(record)
        assert self.repository.exists("test-id") is True
        assert self.repository.exists("nonexistent-id") is False

    def test_count(self):
        assert self.repository.count() == 0
        record1 = PaymentRecord(
            id="id1",
            card_number="4111111111111111",
            last_four_digits="1111",
            expiry_month=12,
            expiry_year=2025,
            currency="GBP",
            amount=1000,
            cvv="123",
            status=PaymentStatus.AUTHORIZED,
        )
        self.repository.create(record1)
        assert self.repository.count() == 1
        record2 = PaymentRecord(
            id="id2",
            card_number="4222222222222222",
            last_four_digits="2222",
            expiry_month=6,
            expiry_year=2026,
            currency="USD",
            amount=2000,
            cvv="456",
            status=PaymentStatus.DECLINED,
        )
        self.repository.create(record2)
        assert self.repository.count() == 2

    def test_clear(self):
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
        )
        self.repository.create(record)
        assert self.repository.count() == 1
        self.repository.clear()
        assert self.repository.count() == 0
        assert not self.repository.exists("test-id")