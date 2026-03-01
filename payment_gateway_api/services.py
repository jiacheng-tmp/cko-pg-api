import httpx
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
import logging

from .models import (
    PaymentStatus,
    BankRequest,
    BankResponse,
    PaymentRecord,
    PaymentRequest,
    PaymentResponse,
    CardDetails,
)
from .repository import repository
from .exceptions import (
    ValidationError,
    BankError,
    BankUnavailableError,
    BankBadRequestError,
    PaymentNotFoundError,
    DuplicateRequestError,
)

logger = logging.getLogger(__name__)


class BankClient:
    def __init__(self, base_url: str = "http://localhost:8080"):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=30.0)

    async def process_payment(self, bank_request: BankRequest) -> BankResponse:
        url = f"{self.base_url}/payments"
        try:
            response = await self.client.post(
                url,
                json=bank_request.model_dump(),
                headers={"Content-Type": "application/json"},
            )
        except httpx.RequestError as e:
            logger.error(f"Bank request failed: {e}")
            raise BankError(f"Failed to connect to bank simulator: {e}")

        if response.status_code == 400:
            raise BankBadRequestError(
                f"Bank rejected request: {response.text}"
            )
        elif response.status_code == 503:
            raise BankUnavailableError("Bank simulator unavailable")
        elif response.status_code != 200:
            raise BankError(
                f"Bank returned unexpected status {response.status_code}: {response.text}"
            )

        try:
            bank_response = BankResponse(**response.json())
        except Exception as e:
            logger.error(f"Failed to parse bank response: {e}, response: {response.text}")
            raise BankError(f"Invalid response from bank: {e}")

        return bank_response

    async def close(self):
        await self.client.aclose()


class PaymentService:
    def __init__(self, bank_client: Optional[BankClient] = None):
        self.bank_client = bank_client or BankClient()

    def _mask_card_number(self, card_number: str) -> str:
        return card_number[-4:]

    def _create_bank_request_from_payment_request(self, payment_request: PaymentRequest) -> BankRequest:
        expiry_date = f"{payment_request.expiry_month:02d}/{payment_request.expiry_year}"
        return BankRequest(
            card_number=payment_request.card_number,
            expiry_date=expiry_date,
            currency=payment_request.currency,
            amount=payment_request.amount,
            cvv=payment_request.cvv,
        )

    def _create_payment_record(self, payment_request: PaymentRequest, status: PaymentStatus, authorization_code: Optional[str] = None, bank_error: Optional[str] = None) -> PaymentRecord:
        card_details = CardDetails(
            card_number=payment_request.card_number,
            expiry_month=payment_request.expiry_month,
            expiry_year=payment_request.expiry_year,
            cvv=payment_request.cvv,
        )
        return PaymentRecord(
            id=payment_request.payment_id,
            amount=payment_request.amount,
            currency=payment_request.currency,
            card_details=card_details,
            status=status.value,
            last_four_card_digits=self._mask_card_number(payment_request.card_number),
            authorization_code=authorization_code,
            bank_error=bank_error,
        )

    def _create_payment_response(self, payment_record: PaymentRecord) -> PaymentResponse:
        return PaymentResponse(
            id=payment_record.id,
            status=PaymentStatus(payment_record.status),
            last_four_card_digits=payment_record.last_four_card_digits,
            expiry_month=payment_record.card_details.expiry_month,
            expiry_year=payment_record.card_details.expiry_year,
            currency=payment_record.currency,
            amount=payment_record.amount,
        )


    async def process_payment(self, payment_request: PaymentRequest) -> PaymentResponse:
        logger.info(f"Processing payment: {payment_request.amount} {payment_request.currency}")

        if repository.exists(payment_request.payment_id):
            logger.warning(f"Duplicate payment ID detected: {payment_request.payment_id}")
            raise DuplicateRequestError(
                f"Payment with payment_id '{payment_request.payment_id}' already exists",
                payment_id=payment_request.payment_id
            )

        bank_request = self._create_bank_request_from_payment_request(payment_request)

        try:
            bank_response = await self.bank_client.process_payment(bank_request)

            if bank_response.authorized:
                status = PaymentStatus.AUTHORIZED
                authorization_code = bank_response.authorization_code
                bank_error = None
            else:
                status = PaymentStatus.DECLINED
                authorization_code = None
                bank_error = "Bank declined payment"

        except BankUnavailableError as e:
            status = PaymentStatus.REJECTED
            authorization_code = None
            bank_error = f"Bank unavailable: {str(e)}"
            payment_record = self._create_payment_record(payment_request, status, authorization_code, bank_error)
            repository.create(payment_record)
            raise
        except BankError as e:
            status = PaymentStatus.REJECTED
            authorization_code = None
            bank_error = f"Bank error: {str(e)}"
            payment_record = self._create_payment_record(payment_request, status, authorization_code, bank_error)
            repository.create(payment_record)
            raise

        payment_record = self._create_payment_record(payment_request, status, authorization_code, bank_error)
        repository.create(payment_record)

        return self._create_payment_response(payment_record)

    async def get_payment_status(self, payment_id: str) -> PaymentResponse:
        logger.info(f"Getting payment status: {payment_id}")
        payment = repository.get(payment_id)
        return self._create_payment_response(payment)

    async def close(self):
        await self.bank_client.close()


# Global service instance
payment_service = PaymentService()