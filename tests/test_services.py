import pytest
import httpx
import uuid
from unittest.mock import AsyncMock, patch
from datetime import datetime
from payment_gateway_api.models import PaymentStatus, BankRequest, CardDetails, PaymentRequest, PaymentResponse
from payment_gateway_api.services import PaymentService, BankClient
from payment_gateway_api.exceptions import BankError, BankUnavailableError, BankBadRequestError, DuplicateRequestError


@pytest.mark.unit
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


@pytest.mark.unit
class TestPaymentService:
    @pytest.fixture
    def payment_service(self):
        return PaymentService()

    @pytest.fixture
    def valid_payment_request(self):
        return PaymentRequest(
            payment_id=str(uuid.uuid4()),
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

    def test_create_bank_request_from_payment_request(self, payment_service, valid_payment_request):
        bank_request = payment_service._create_bank_request_from_payment_request(valid_payment_request)
        assert bank_request.card_number == "4111111111111111"
        assert bank_request.expiry_date == f"12/{datetime.now().year + 1}"
        assert bank_request.currency == "GBP"
        assert bank_request.amount == 1000
        assert bank_request.cvv == "123"

    def test_create_payment_record(self, payment_service, valid_payment_request):
        payment_record = payment_service._create_payment_record(
            valid_payment_request,
            PaymentStatus.AUTHORIZED,
            authorization_code="auth-123",
            bank_error=None
        )
        assert payment_record.id == valid_payment_request.payment_id
        assert payment_record.amount == valid_payment_request.amount
        assert payment_record.currency == valid_payment_request.currency
        assert payment_record.card_details.card_number == valid_payment_request.card_number
        assert payment_record.status == PaymentStatus.AUTHORIZED.value
        assert payment_record.last_four_card_digits == "1111"
        assert payment_record.authorization_code == "auth-123"
        assert payment_record.bank_error is None

    def test_create_payment_response(self, payment_service, valid_payment_request):
        from payment_gateway_api.models import PaymentRecord
        card_details = CardDetails(
            card_number=valid_payment_request.card_number,
            expiry_month=valid_payment_request.expiry_month,
            expiry_year=valid_payment_request.expiry_year,
            cvv=valid_payment_request.cvv,
        )
        payment_record = PaymentRecord(
            id=valid_payment_request.payment_id,
            amount=valid_payment_request.amount,
            currency=valid_payment_request.currency,
            card_details=card_details,
            status=PaymentStatus.AUTHORIZED.value,
            last_four_card_digits="1111",
            authorization_code="auth-123",
            bank_error=None,
        )
        response = payment_service._create_payment_response(payment_record)
        assert response.id == valid_payment_request.payment_id
        assert response.status == PaymentStatus.AUTHORIZED
        assert response.last_four_card_digits == "1111"
        assert response.expiry_month == valid_payment_request.expiry_month
        assert response.expiry_year == valid_payment_request.expiry_year
        assert response.currency == valid_payment_request.currency
        assert response.amount == valid_payment_request.amount

    @pytest.mark.asyncio
    async def test_process_payment_success_authorized(self, payment_service, valid_payment_request):
        from payment_gateway_api.repository import repository
        repository.clear()

        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = mock_bank_response
            response = await payment_service.process_payment(valid_payment_request)
            assert response.id == valid_payment_request.payment_id
            assert response.status == PaymentStatus.AUTHORIZED
            assert response.last_four_card_digits == "1111"
            assert response.expiry_month == valid_payment_request.expiry_month
            assert response.expiry_year == valid_payment_request.expiry_year
            assert response.currency == valid_payment_request.currency
            assert response.amount == valid_payment_request.amount

            payment_record = repository.get(valid_payment_request.payment_id)
            assert payment_record.status == PaymentStatus.AUTHORIZED.value
            assert payment_record.authorization_code == "auth-123"
            assert payment_record.bank_error is None

    @pytest.mark.asyncio
    async def test_process_payment_success_declined(self, payment_service, valid_payment_request):
        from payment_gateway_api.repository import repository
        repository.clear()

        mock_bank_response = type('obj', (object,), {
            'authorized': False,
            'authorization_code': ''
        })
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = mock_bank_response
            response = await payment_service.process_payment(valid_payment_request)
            assert response.id == valid_payment_request.payment_id
            assert response.status == PaymentStatus.DECLINED
            assert response.last_four_card_digits == "1111"

            payment_record = repository.get(valid_payment_request.payment_id)
            assert payment_record.status == PaymentStatus.DECLINED.value
            assert payment_record.authorization_code is None
            assert payment_record.bank_error == "Bank declined payment"

    @pytest.mark.asyncio
    async def test_process_payment_duplicate_payment_id(self, payment_service, valid_payment_request):
        from payment_gateway_api.repository import repository
        repository.clear()

        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = mock_bank_response
            await payment_service.process_payment(valid_payment_request)

        with pytest.raises(DuplicateRequestError) as exc_info:
            await payment_service.process_payment(valid_payment_request)
        assert exc_info.value.payment_id == valid_payment_request.payment_id

    @pytest.mark.asyncio
    async def test_process_payment_bank_unavailable(self, payment_service, valid_payment_request):
        from payment_gateway_api.repository import repository
        repository.clear()

        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.side_effect = BankUnavailableError("Bank unavailable")
            with pytest.raises(BankUnavailableError):
                await payment_service.process_payment(valid_payment_request)

        payment_record = repository.get(valid_payment_request.payment_id)
        assert payment_record.status == PaymentStatus.REJECTED.value
        assert payment_record.bank_error == "Bank unavailable: Bank unavailable"

    @pytest.mark.asyncio
    async def test_process_payment_bank_error(self, payment_service, valid_payment_request):
        from payment_gateway_api.repository import repository
        repository.clear()

        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.side_effect = BankError("Bank error")
            with pytest.raises(BankError):
                await payment_service.process_payment(valid_payment_request)

        payment_record = repository.get(valid_payment_request.payment_id)
        assert payment_record.status == PaymentStatus.REJECTED.value
        assert payment_record.bank_error == "Bank error: Bank error"

    @pytest.mark.asyncio
    async def test_get_payment_status(self, payment_service, valid_payment_request):
        from payment_gateway_api.repository import repository
        repository.clear()

        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        with patch.object(payment_service.bank_client, 'process_payment', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = mock_bank_response
            await payment_service.process_payment(valid_payment_request)

        response = await payment_service.get_payment_status(valid_payment_request.payment_id)
        assert response.id == valid_payment_request.payment_id
        assert response.status == PaymentStatus.AUTHORIZED
        assert response.last_four_card_digits == "1111"
        assert response.expiry_month == valid_payment_request.expiry_month
        assert response.expiry_year == valid_payment_request.expiry_year
        assert response.currency == valid_payment_request.currency
        assert response.amount == valid_payment_request.amount

    @pytest.mark.asyncio
    async def test_close(self, payment_service):
        with patch.object(payment_service.bank_client, 'close', new_callable=AsyncMock) as mock_close:
            await payment_service.close()
            mock_close.assert_called_once()