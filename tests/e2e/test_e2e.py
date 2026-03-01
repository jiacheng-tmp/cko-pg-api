import pytest
import uuid
import copy
from datetime import datetime


@pytest.mark.e2e
class TestPaymentGatewayE2E:

    @pytest.mark.parametrize("last_digit,expected_status", [
        ("1", "Authorized"),  # Odd digits: authorized -> Authorized
        ("2", "Declined"),   # Even digits (except 0): declined -> Declined
    ])
    def test_payment_scenarios_by_card_last_digit(
        self, api_client, valid_payment_data, last_digit, expected_status
    ):
        data = valid_payment_data.copy()
        data["card_number"] = "411111111111111" + last_digit

        response = api_client.process_payment(data)
        assert response.status_code == 201, f"Expected 201, got {response.status_code}: {response.text}"
        json_response = response.json()
        assert json_response["id"] == data["payment_id"]
        assert json_response["status"] == expected_status
        assert json_response["last_four_card_digits"] == "111" + last_digit
        assert json_response["currency"] == data["currency"]
        assert json_response["amount"] == data["amount"]
        assert json_response["expiry_month"] == data["expiry_month"]
        assert json_response["expiry_year"] == data["expiry_year"]

        get_response = api_client.get_payment(data["payment_id"])
        assert get_response.status_code == 200
        retrieved = get_response.json()
        assert retrieved["id"] == data["payment_id"]
        assert retrieved["status"] == expected_status

    def test_payment_with_card_ending_in_0_service_unavailable(
        self, api_client, valid_payment_data
    ):
        data = valid_payment_data.copy()
        data["card_number"] = "4111111111111110"

        response = api_client.process_payment(data)
        assert response.status_code == 503, f"Expected 503, got {response.status_code}: {response.text}"
        json_response = response.json()
        assert json_response["error"] == "BankUnavailableError"

    def test_payment_validation_errors(self, api_client, valid_payment_data):
        data = valid_payment_data.copy()
        del data["amount"]
        response = api_client.process_payment(data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"
        assert json_response["status"] == "Rejected"

    def test_payment_with_invalid_card_number(self, api_client, valid_payment_data):
        data = valid_payment_data.copy()
        data["card_number"] = "123"
        response = api_client.process_payment(data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"

    def test_payment_with_expired_card(self, api_client, valid_payment_data):
        data = valid_payment_data.copy()
        data["expiry_year"] = datetime.now().year - 1
        response = api_client.process_payment(data)
        assert response.status_code == 400
        json_response = response.json()
        assert json_response["error"] == "ValidationError"

    def test_payment_retrieval_not_found(self, api_client):
        non_existent_id = str(uuid.uuid4())
        response = api_client.get_payment(non_existent_id)
        assert response.status_code == 404
        json_response = response.json()
        assert json_response["error"] == "NotFoundError"

    def test_ping_endpoint(self, api_client):
        response = api_client.ping()
        assert response.status_code == 200
        assert response.json() == {"app": "payment-gateway-api"}

    def test_payment_card_masking(self, api_client, valid_payment_data):
        data = valid_payment_data.copy()
        data["card_number"] = "1234567890123456"
        response = api_client.process_payment(data)
        assert response.status_code == 201
        json_response = response.json()
        assert json_response["last_four_card_digits"] == "3456"

    @pytest.mark.parametrize("currency", ["GBP", "USD", "EUR"])
    def test_payment_with_different_currencies(
        self, api_client, valid_payment_data, currency
    ):
        data = valid_payment_data.copy()
        data["currency"] = currency
        data["card_number"] = "4111111111111111"

        response = api_client.process_payment(data)
        assert response.status_code == 201
        json_response = response.json()
        assert json_response["currency"] == currency
        assert json_response["status"] == "Authorized"

    @pytest.mark.slow
    def test_concurrent_payments(self, api_client, valid_payment_data):
        import concurrent.futures

        payment_infos = []
        for i in range(1, 6):
            data = valid_payment_data.copy()
            data["payment_id"] = str(uuid.uuid4())
            data["card_number"] = f"411111111111111{i}"
            payment_infos.append(data)

        def process_payment(data):
            return api_client.process_payment(data)

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(process_payment, payment_infos[i]) for i in range(5)]
            concurrent.futures.wait(futures, return_when=concurrent.futures.ALL_COMPLETED)

        for i, future in enumerate(futures):
            response = future.result()
            assert response.status_code == 200 or response.status_code == 201
            json_response = response.json()
            last_digit = str(i + 1)
            expected_status = "Authorized" if int(last_digit) % 2 == 1 else "Declined"
            assert json_response["status"] == expected_status

    def test_duplicate_payment_id_detection(self, api_client, valid_payment_data):
        response = api_client.process_payment(valid_payment_data)
        assert response.status_code == 201
        json_response = response.json()
        original_payment_id = json_response["id"]

        duplicate_response = api_client.process_payment(valid_payment_data)
        assert duplicate_response.status_code == 409
        duplicate_json = duplicate_response.json()
        assert duplicate_json["error"] == "DuplicateRequestError"
        assert duplicate_json["status"] == "Rejected"
        assert duplicate_json["payment_id"] == original_payment_id