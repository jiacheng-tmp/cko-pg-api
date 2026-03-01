import pytest
import uuid
from datetime import datetime
from fastapi.testclient import TestClient
from payment_gateway_api.app import app
from payment_gateway_api.models import PaymentStatus, PaymentRequest, PaymentResponse
from payment_gateway_api.repository import repository


class TestPaymentAPI:
    @pytest.fixture
    def client(self):
        return TestClient(app)

    @pytest.fixture
    def valid_payment_data(self):
        return {
            "payment_id": str(uuid.uuid4()),
            "card_number": "4111111111111111",
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
            "currency": "GBP",
            "amount": 1000,
            "cvv": "123",
        }

    def setup_method(self):
        repository.clear()

    @pytest.mark.unit
    def test_ping_endpoint(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert response.json() == {"app": "payment-gateway-api"}

    @pytest.mark.unit
    def test_process_payment_amount_validation(self, client, valid_payment_data):
        invalid_data = valid_payment_data.copy()
        invalid_data["amount"] = 0
        response = client.post("/payments", json=invalid_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"
        assert json_response["status"] == "Rejected"

    @pytest.mark.unit
    def test_process_payment_invalid_currency(self, client, valid_payment_data):
        invalid_data = valid_payment_data.copy()
        invalid_data["currency"] = "JPY"
        response = client.post("/payments", json=invalid_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"
        assert json_response["status"] == "Rejected"

    @pytest.mark.unit
    def test_process_payment_expired_card(self, client, valid_payment_data):
        invalid_data = valid_payment_data.copy()
        invalid_data["expiry_year"] = datetime.now().year - 1
        response = client.post("/payments", json=invalid_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"
        assert json_response["status"] == "Rejected"

    @pytest.mark.unit
    def test_process_payment_missing_fields(self, client):
        incomplete_data = {
            "payment_id": str(uuid.uuid4()),
            "card_number": "4111111111111111",
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
        }
        response = client.post("/payments", json=incomplete_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"
        assert json_response["status"] == "Rejected"

    @pytest.mark.unit
    @pytest.mark.parametrize("currency", ["GBP", "USD", "EUR"])
    def test_process_payment_valid_currencies(self, client, valid_payment_data, currency, mocker):
        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        mocker.patch(
            "payment_gateway_api.services.BankClient.process_payment",
            return_value=mock_bank_response
        )
        data = valid_payment_data.copy()
        data["currency"] = currency
        response = client.post("/payments", json=data)
        assert response.status_code == 201

    @pytest.mark.unit
    def test_get_payment_status_not_found(self, client):
        response = client.get(f"/payments/{uuid.uuid4()}")
        assert response.status_code == 404
        json_response = response.json()
        assert json_response["error"] == "NotFoundError"

    @pytest.mark.integration
    def test_process_payment_success_integration(self, client, valid_payment_data, mocker):
        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        mocker.patch(
            "payment_gateway_api.services.BankClient.process_payment",
            return_value=mock_bank_response
        )
        response = client.post("/payments", json=valid_payment_data)
        assert response.status_code == 201
        response_json = response.json()
        assert response_json["id"] == valid_payment_data["payment_id"]
        assert response_json["status"] == PaymentStatus.AUTHORIZED
        assert response_json["last_four_card_digits"] == "1111"
        assert response_json["expiry_month"] == valid_payment_data["expiry_month"]
        assert response_json["expiry_year"] == valid_payment_data["expiry_year"]
        assert response_json["currency"] == valid_payment_data["currency"]
        assert response_json["amount"] == valid_payment_data["amount"]

        status_response = client.get(f"/payments/{valid_payment_data['payment_id']}")
        assert status_response.status_code == 200
        status_json = status_response.json()
        assert status_json["id"] == valid_payment_data["payment_id"]
        assert status_json["status"] == PaymentStatus.AUTHORIZED

    @pytest.mark.integration
    def test_process_payment_declined_integration(self, client, valid_payment_data, mocker):
        mock_bank_response = type('obj', (object,), {
            'authorized': False,
            'authorization_code': ''
        })
        mocker.patch(
            "payment_gateway_api.services.BankClient.process_payment",
            return_value=mock_bank_response
        )
        response = client.post("/payments", json=valid_payment_data)
        assert response.status_code == 201
        response_json = response.json()
        assert response_json["status"] == PaymentStatus.DECLINED
        assert response_json["last_four_card_digits"] == "1111"

    @pytest.mark.integration
    def test_process_payment_bank_unavailable(self, client, valid_payment_data, mocker):
        from payment_gateway_api.exceptions import BankUnavailableError
        mocker.patch(
            "payment_gateway_api.services.BankClient.process_payment",
            side_effect=BankUnavailableError("Bank unavailable")
        )
        response = client.post("/payments", json=valid_payment_data)
        assert response.status_code == 503
        json_response = response.json()
        assert json_response["error"] == "BankUnavailableError"

    @pytest.mark.integration
    def test_process_payment_bank_error(self, client, valid_payment_data, mocker):
        from payment_gateway_api.exceptions import BankError
        mocker.patch(
            "payment_gateway_api.services.BankClient.process_payment",
            side_effect=BankError("Bank error")
        )
        response = client.post("/payments", json=valid_payment_data)
        assert response.status_code == 502
        json_response = response.json()
        assert json_response["error"] == "BankError"

    @pytest.mark.integration
    def test_process_payment_card_masking(self, client, valid_payment_data, mocker):
        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        mocker.patch(
            "payment_gateway_api.services.BankClient.process_payment",
            return_value=mock_bank_response
        )
        data = valid_payment_data.copy()
        data["card_number"] = "1234567890123456"
        response = client.post("/payments", json=data)
        assert response.status_code == 201
        response_json = response.json()
        assert response_json["last_four_card_digits"] == "3456"

    @pytest.mark.integration
    def test_process_payment_cvv_validation(self, client, valid_payment_data):
        invalid_data = valid_payment_data.copy()
        invalid_data["cvv"] = "12"
        response = client.post("/payments", json=invalid_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"

    @pytest.mark.integration
    def test_duplicate_payment_id(self, client, valid_payment_data, mocker):
        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        mocker.patch(
            "payment_gateway_api.services.BankClient.process_payment",
            return_value=mock_bank_response
        )
        response = client.post("/payments", json=valid_payment_data)
        assert response.status_code == 201

        response2 = client.post("/payments", json=valid_payment_data)
        assert response2.status_code == 409
        json_response = response2.json()
        assert json_response["error"] == "DuplicateRequestError"
        assert json_response["payment_id"] == valid_payment_data["payment_id"]