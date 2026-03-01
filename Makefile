.PHONY: install
install:
	@poetry install

.PHONY: run
run:
	@poetry run python main.py

.PHONY: test
test:
	@poetry run python -m pytest -vv

.PHONY: test-unit
test-unit:
	@poetry run python -m pytest -m "unit" -vv

.PHONY: test-integration
test-integration:
	@poetry run python -m pytest -m "integration" -vv

.PHONY: test-e2e
test-e2e:
	@echo "Starting bank simulator..."
	@docker-compose up -d
	@sleep 5  # Wait for bank simulator to start
	@echo "Running E2E tests..."
	@poetry run python -m pytest tests/e2e/test_e2e.py --run-e2e -vv
	@echo "Stopping bank simulator..."
	@docker-compose down

.PHONY: test-all
test-all: test-unit test-integration test-e2e

.PHONY: test-coverage
test-coverage:
	@poetry run python -m pytest --cov=payment_gateway_api --cov-report=html --cov-report=term tests/