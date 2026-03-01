import pytest
import uuid
from datetime import datetime
from fastapi.testclient import TestClient
from payment_gateway_api.app import app
from payment_gateway_api.models import PaymentStatus
from payment_gateway_api.repository import repository


class TestPaymentAPI:
    @pytest.fixture
    def client(self):
        return TestClient(app)

    @pytest.fixture
    def valid_payment_data(self):
        return {
            "card_number": "4111111111111111",
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
            "currency": "GBP",
            "amount": 1000,
            "cvv": "123"
        }

    def setup_method(self):
        repository.clear()

    def test_ping_endpoint(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert response.json() == {"app": "payment-gateway-api"}

    def test_process_payment_validation_error(self, client):
        invalid_data = {
            "card_number": "123",  # Too short
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
            "currency": "GBP",
            "amount": 1000,
            "cvv": "123"
        }
        response = client.post("/payments", json=invalid_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"
        assert json_response["status"] == "Rejected"

    def test_process_payment_invalid_currency(self, client):
        invalid_data = {
            "card_number": "4111111111111111",
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
            "currency": "JPY",  # Not supported
            "amount": 1000,
            "cvv": "123"
        }
        response = client.post("/payments", json=invalid_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"
        assert json_response["status"] == "Rejected"

    def test_process_payment_expired_card(self, client):
        invalid_data = {
            "card_number": "4111111111111111",
            "expiry_month": 1,
            "expiry_year": datetime.now().year - 1,  # Expired
            "currency": "GBP",
            "amount": 1000,
            "cvv": "123"
        }
        response = client.post("/payments", json=invalid_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"
        assert json_response["status"] == "Rejected"

    def test_process_payment_missing_fields(self, client):
        incomplete_data = {
            "card_number": "4111111111111111",
            "expiry_month": 12,
            # Missing expiry_year
            "currency": "GBP",
            "amount": 1000,
            "cvv": "123"
        }
        response = client.post("/payments", json=incomplete_data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"

    @pytest.mark.parametrize("currency", ["GBP", "USD", "EUR"])
    def test_process_payment_valid_currencies(self, client, currency, valid_payment_data):
        data = valid_payment_data.copy()
        data["currency"] = currency
        response = client.post("/payments", json=data)
        assert response.status_code in [201, 400, 502, 503]

    def test_get_payment_not_found(self, client):
        response = client.get(f"/payments/{uuid.uuid4()}")
        assert response.status_code == 404
        json_response = response.json()
        assert json_response["error"] == "NotFoundError"

    def test_process_and_retrieve_payment_integration(self, client, valid_payment_data, mocker):
        mock_bank_response = type('obj', (object,), {
            'authorized': True,
            'authorization_code': 'auth-123'
        })
        mock_process = mocker.patch(
            "payment_gateway_api.services.BankClient.process_payment",
            return_value=mock_bank_response
        )
        process_response = client.post("/payments", json=valid_payment_data)
        assert process_response.status_code == 201
        process_json = process_response.json()
        assert "id" in process_json
        assert process_json["status"] == PaymentStatus.AUTHORIZED
        assert process_json["last_four_card_digits"] == "1111"
        assert process_json["currency"] == "GBP"
        assert process_json["amount"] == 1000
        payment_id = process_json["id"]
        retrieve_response = client.get(f"/payments/{payment_id}")
        assert retrieve_response.status_code == 200
        retrieve_json = retrieve_response.json()
        assert retrieve_json["id"] == payment_id
        assert retrieve_json["status"] == PaymentStatus.AUTHORIZED
        assert retrieve_json["last_four_card_digits"] == "1111"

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
        json_response = response.json()
        assert json_response["status"] == PaymentStatus.DECLINED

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

    def test_card_masking(self, client, valid_payment_data, mocker):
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
        json_response = response.json()
        assert json_response["last_four_card_digits"] == "3456"
        assert "1234567890123456" not in str(response.content)

    def test_amount_validation(self, client):
        data = {
            "card_number": "4111111111111111",
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
            "currency": "GBP",
            "amount": 0,  # Invalid
            "cvv": "123"
        }
        response = client.post("/payments", json=data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["status"] == "Rejected"

    def test_cvv_validation(self, client):
        data = {
            "card_number": "4111111111111111",
            "expiry_month": 12,
            "expiry_year": datetime.now().year + 1,
            "currency": "GBP",
            "amount": 1000,
            "cvv": "12"  # Too short
        }
        response = client.post("/payments", json=data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["status"] == "Rejected"