import pytest
import os
import sys
import uuid
from pathlib import Path


# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def pytest_addoption(parser):
    parser.addoption(
        "--run-e2e",
        action="store_true",
        default=False,
        help="Run end-to-end tests (requires Docker and bank simulator)"
    )
    parser.addoption(
        "--e2e-timeout",
        type=int,
        default=30,
        help="Timeout for e2e service startup in seconds"
    )


def pytest_configure(config):
    config.addinivalue_line("markers", "e2e: marks tests as end-to-end (requires external services)")
    config.addinivalue_line("markers", "unit: marks tests as unit tests")
    config.addinivalue_line("markers", "integration: marks tests as integration tests")
    config.addinivalue_line("markers", "slow: marks tests as slow-running")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--run-e2e"):
        skip_e2e = pytest.mark.skip(reason="Need --run-e2e option to run")
        for item in items:
            if "e2e" in item.keywords:
                item.add_marker(skip_e2e)




@pytest.fixture(autouse=True)
def clear_repository_between_tests():
    from payment_gateway_api.repository import repository
    repository.clear()
    yield
    repository.clear()