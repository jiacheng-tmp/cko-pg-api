.PHONY: install
install:
	@poetry install

.PHONY: start-bank
start-bank:
	@echo "Starting bank simulator..."
	@docker-compose up -d
	@sleep 5  # Wait for bank simulator to start

.PHONY: stop-bank
stop-bank:
	@echo "Stopping bank simulator..."
	@docker-compose down

.PHONY: stop
stop: stop-bank

.PHONY: run
run: start-bank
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
	@$(MAKE) start-bank
	@echo "Running E2E tests..."
	@poetry run python -m pytest tests/e2e/test_e2e.py --run-e2e -vv
	@$(MAKE) stop-bank

.PHONY: test-all
test-all: test-unit test-integration test-e2e

.PHONY: test-coverage
test-coverage:
	@poetry run python -m pytest --cov=payment_gateway_api --cov-report=html --cov-report=term tests/

# Docker commands
.PHONY: docker-build
docker-build:
	@docker build -t payment-gateway-api:latest .

.PHONY: docker-run
docker-run: docker-build
	@docker-compose up --build

.PHONY: docker-up
docker-up:
	@docker-compose up -d

.PHONY: docker-down
docker-down:
	@docker-compose down

.PHONY: docker-logs
docker-logs:
	@docker-compose logs -f

.PHONY: docker-clean
docker-clean:
	@docker-compose down -v --remove-orphans
	@docker image prune -f