import pytest
import httpx
from unittest.mock import AsyncMock, patch
from datetime import datetime
from payment_gateway_api.models import PaymentRequest, PaymentStatus, BankRequest
from payment_gateway_api.services import PaymentService, BankClient
from payment_gateway_api.exceptions import BankError, BankUnavailableError, BankBadRequestError


class TestBankClient:
    @pytest.fixture
    def bank_client(self):
        return BankClient()

    @pytest.mark.asyncio
    async def test_process_payment_success_authorized(self, bank_client):
        mock_response = httpx.Response(200, json={"authorized": True, "authorization_code": "auth-123"})
        with patch.object(bank_client.client, 'post', new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            bank_request = BankRequest(
                card_number="4111111111111111",
                expiry_date="12/2025",
                currency="GBP",
                amount=1000,
                cvv="123"
            )
            response = await bank_client.process_payment(bank_request)
            assert response.authorized is True
            assert response.authorization_code == "auth-123"

    @pytest.mark.asyncio
    async def test_process_payment_success_declined(self, bank_client):
        mock_response = httpx.Response(200, json={"authorized": False, "authorization_code": ""})
        with patch.object(bank_client.client, 'post', new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            bank_request = BankRequest(
                card_number="4111111111111111",
                expiry_date="12/2025",
                currency="GBP",
                amount=1000,
                cvv="123"
            )
            response = await bank_client.process_payment(bank_request)
            assert response.authorized is False
            assert response.authorization_code == ""

    @pytest.mark.asyncio
    async def test_process_payment_bad_request(self, bank_client):
        mock_response = httpx.Response(400, json={"error_message": "Missing fields"})
        with patch.object(bank_client.client, 'post', new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            bank_request = BankRequest(
                card_number="4111111111111111",
                expiry_date="12/2025",
                currency="GBP",
                amount=1000,
                cvv="123"
            )
            with pytest.raises(BankBadRequestError):
                await bank_client.process_payment(bank_request)

    @pytest.mark.asyncio
    async def test_process_payment_unavailable(self, bank_client):
        mock_response = httpx.Response(503, json={})
        with patch.object(bank_client.client, 'post', new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            bank_request = BankRequest(
                card_number="4111111111111111",
                expiry_date="12/2025",
                currency="GBP",
                amount=1000,
                cvv="123"
            )
            with pytest.raises(BankUnavailableError):
                await bank_client.process_payment(bank_request)

    @pytest.mark.asyncio
    async def test_process_payment_other_error(self, bank_client):
        mock_response = httpx.Response(500, json={"error": "Internal error"})
        with patch.object(bank_client.client, 'post', new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            bank_request = BankRequest(
                card_number="4111111111111111",
                expiry_date="12/2025",
                currency="GBP",
                amount=1000,
                cvv="123"
            )
            with pytest.raises(BankError):
                await bank_client.process_payment(bank_request)

    @pytest.mark.asyncio
    async def test_process_payment_invalid_response(self, bank_client):
        # Simulate response with invalid JSON structure (missing 'authorized' field)
        mock_response = httpx.Response(200, json={"invalid": "response"})
        with patch.object(bank_client.client, 'post', new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            bank_request = BankRequest(
                card_number="4111111111111111",
                expiry_date="12/2025",
                currency="GBP",
                amount=1000,
                cvv="123"
            )
            with pytest.raises(BankError):
                await bank_client.process_payment(bank_request)

    @pytest.mark.asyncio
    async def test_process_payment_invalid_json_response(self, bank_client):
        # Simulate response with invalid JSON format
        mock_response = httpx.Response(200, content=b"invalid json")
        with patch.object(bank_client.client, 'post', new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            bank_request = BankRequest(
                card_number="4111111111111111",
                expiry_date="12/2025",
                currency="GBP",
                amount=1000,
                cvv="123"
            )
            with pytest.raises(BankError):
                await bank_client.process_payment(bank_request)

    @pytest.mark.asyncio
    async def test_process_payment_request_error(self, bank_client):
        with patch.object(bank_client.client, 'post', new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.RequestError("Connection failed")
            bank_request = BankRequest(
                card_number="4111111111111111",
                expiry_date="12/2025",
                currency="GBP",
                amount=1000,
                cvv="123"
            )
            with pytest.raises(BankError):
                await bank_client.process_payment(bank_request)

    @pytest.mark.asyncio
    async def test_close(self, bank_client):
        with patch.object(bank_client.client, 'aclose', new_callable=AsyncMock) as mock_close:
            await bank_client.close()
            mock_close.assert_called_once()


class TestPaymentService:
    @pytest.fixture
    def payment_service(self):
        return PaymentService()

    @pytest.fixture
    def valid_payment_request(self):
        return PaymentRequest(
            card_number="4111111111111111",
            expiry_month=12,
            expiry_year=datetime.now().year + 1,
            currency="GBP",
            amount=1000,
            cvv="123",
        )

    def test_mask_card_number(self, payment_service):
        masked = payment_service._mask_card_number("4111111111111111")
        assert masked == "1111"

    def test_create_bank_request(self, payment_service, valid_payment_request):
        bank_request = payment_service._create_bank_request(valid_payment_request)
        assert bank_request.card_number == "4111111111111111"
        assert bank_request.expiry_date == "12/2024" if datetime.now().year == 2023 else f"12/{datetime.now().year + 1}"
        assert bank_request.currency == "GBP"
        assert bank_request.amount == 1000
        assert bank_request.cvv == "123"

    def test_create_payment_record(self, payment_service, valid_payment_request):
        record = payment_service._create_payment_record(valid_payment_request, PaymentStatus.AUTHORIZED, "auth-123")
        assert record.card_number == "4111111111111111"
        assert record.last_four_digits == "1111"
        assert record.status == PaymentStatus.AUTHORIZED
        assert record.authorization_code == "auth-123"

    def test_create_payment_response(self, payment_service):
        from payment_gateway_api.models import PaymentRecord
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
        response = payment_service._create_payment_response(record)
        assert response.id == "test-id"
        assert response.status == PaymentStatus.AUTHORIZED
        assert response.last_four_card_digits == "1111"

    @pytest.mark.asyncio
    async def test_process_payment_authorized(self, payment_service, valid_payment_request):
        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = mock_bank_response
            response = await payment_service.process_payment(valid_payment_request)
            assert response.status == PaymentStatus.AUTHORIZED
            assert response.last_four_card_digits == "1111"
            assert response.id is not None

    @pytest.mark.asyncio
    async def test_process_payment_declined(self, payment_service, valid_payment_request):
        mock_bank_response = type('obj', (object,), {
            'authorized': False,
            'authorization_code': ''
        })
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = mock_bank_response
            response = await payment_service.process_payment(valid_payment_request)
            assert response.status == PaymentStatus.DECLINED
            assert response.last_four_card_digits == "1111"
            assert response.id is not None

    @pytest.mark.asyncio
    async def test_process_payment_bank_unavailable(self, payment_service, valid_payment_request):
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.side_effect = BankUnavailableError("Bank unavailable")
            with pytest.raises(BankUnavailableError):
                await payment_service.process_payment(valid_payment_request)

    @pytest.mark.asyncio
    async def test_process_payment_bank_bad_request(self, payment_service, valid_payment_request):
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.side_effect = BankBadRequestError("Bad request")
            response = await payment_service.process_payment(valid_payment_request)
            assert response.status == PaymentStatus.REJECTED

    @pytest.mark.asyncio
    async def test_get_payment(self, payment_service, valid_payment_request):
        from payment_gateway_api.repository import repository
        repository.clear()
        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = mock_bank_response
            process_response = await payment_service.process_payment(valid_payment_request)
            payment_id = process_response.id
            retrieve_response = await payment_service.get_payment(payment_id)
            assert retrieve_response.id == payment_id
            assert retrieve_response.status == PaymentStatus.AUTHORIZED
            assert retrieve_response.last_four_card_digits == "1111"

    @pytest.mark.asyncio
    async def test_close(self, payment_service):
        with patch.object(payment_service.bank_client, 'close', new_callable=AsyncMock) as mock_close:
            await payment_service.close()
            mock_close.assert_called_once()