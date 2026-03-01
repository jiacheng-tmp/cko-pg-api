import pytest
import requests
import uuid
from typing import Dict, Any
from datetime import datetime
from pathlib import Path

from .services import ServiceManager


@pytest.fixture(scope="session")
def service_manager():
    project_root = Path(__file__).parent.parent.parent
    manager = ServiceManager(project_root)
    yield manager
    manager.cleanup()


@pytest.fixture(scope="session")
def e2e_services(service_manager, request):
    # Skip E2E services if --run-e2e flag is not provided
    if not request.config.getoption("--run-e2e"):
        pytest.skip("E2E tests require --run-e2e flag")

    timeout = request.config.getoption("--e2e-timeout")

    # Start bank simulator
    if not service_manager.start_bank_simulator(timeout):
        pytest.skip("Bank simulator failed to start")

    # Start API server
    if not service_manager.start_api_server(timeout):
        pytest.skip("API server failed to start")

    yield {
        "bank_url": "http://localhost:8080",
        "api_url": "http://localhost:8000",
    }


@pytest.fixture
def api_client(e2e_services):
    """HTTP client for making real API calls.

    This fixture provides a client that makes actual HTTP requests
    to the running API server (not using TestClient).

    Args:
        e2e_services: Dictionary with service URLs

    Returns:
        APIClient instance with methods for API calls
    """
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()

    # Configure retries for transient failures
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    base_url = e2e_services["api_url"]

    class APIClient:
        def __init__(self, base_url: str):
            self.base_url = base_url

        def process_payment(self, data: Dict[str, Any]) -> requests.Response:
            """POST /payments - Process payment with card details."""
            return session.post(
                f"{self.base_url}/payments",
                json=data,
                timeout=10,
            )

        def get_payment(self, payment_id: str) -> requests.Response:
            """GET /payments/{payment_id} - Retrieve payment status."""
            return session.get(
                f"{self.base_url}/payments/{payment_id}",
                timeout=10,
            )

        def ping(self) -> requests.Response:
            """GET / - Health check."""
            return session.get(f"{self.base_url}/", timeout=5)

    return APIClient(base_url)


@pytest.fixture
def valid_payment_data():
    """Valid payment data for E2E testing (single request with card details)."""
    current_year = datetime.now().year
    return {
        "payment_id": str(uuid.uuid4()),
        "card_number": "4111111111111111",  # Ends with 1 - should be authorized
        "expiry_month": 12,
        "expiry_year": current_year + 1,
        "currency": "GBP",
        "amount": 1000,
        "cvv": "123",
    }



@pytest.fixture(autouse=True)
def clear_repository_for_e2e():
    """Clear repository before each E2E test.

    This ensures test isolation by clearing the in-memory repository
    before each E2E test runs. It's marked as autouse=True so it
    automatically runs for all E2E tests.
    """
    from payment_gateway_api.repository import repository
    repository.clear()
    yield
    repository.clear()