from typing import Dict
from fastapi import FastAPI, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError as PydanticValidationError
import logging

from .models import (
    PaymentRequest,
    PaymentResponse,
)
from .services import payment_service
from .exceptions import (
    ValidationError,
    PaymentNotFoundError,
    BankError,
    BankUnavailableError,
    BankBadRequestError,
    DuplicateRequestError,
)

logger = logging.getLogger(__name__)

app = FastAPI(title="Payment Gateway API", version="1.0.0")


@app.on_event("shutdown")
async def shutdown_event():
    await payment_service.close()


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(request, exc):
    errors = []
    for error in exc.errors():
        field = ".".join(str(loc) for loc in error["loc"])
        errors.append(f"{field}: {error['msg']}")

    error_message = "Validation failed: " + "; ".join(errors)
    logger.warning(f"Validation error: {error_message}")

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "ValidationError",
            "message": error_message,
            "status": "Rejected"
        }
    )


@app.exception_handler(ValidationError)
@app.exception_handler(BankBadRequestError)
async def validation_exception_handler(request, exc):
    logger.warning(f"Validation/bad request error: {exc}")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "ValidationError",
            "message": str(exc),
            "status": "Rejected"
        }
    )


@app.exception_handler(PaymentNotFoundError)
async def not_found_exception_handler(request, exc):
    logger.warning(f"Payment not found: {exc}")
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "error": "NotFoundError",
            "message": str(exc)
        }
    )




@app.exception_handler(DuplicateRequestError)
async def duplicate_request_exception_handler(request, exc):
    logger.warning(f"Duplicate request: {exc}")
    content = {
        "error": "DuplicateRequestError",
        "message": str(exc),
        "status": "Rejected"
    }
    if exc.payment_id:
        content["payment_id"] = exc.payment_id
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content=content
    )


@app.exception_handler(BankUnavailableError)
async def bank_unavailable_exception_handler(request, exc):
    logger.error(f"Bank unavailable: {exc}")
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "error": "BankUnavailableError",
            "message": str(exc)
        }
    )


@app.exception_handler(BankError)
async def bank_exception_handler(request, exc):
    logger.error(f"Bank error: {exc}")
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={
            "error": "BankError",
            "message": str(exc)
        }
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "InternalServerError",
            "message": "An unexpected error occurred"
        }
    )


@app.get("/")
async def ping() -> Dict[str, str]:
    return {"app": "payment-gateway-api"}


@app.post("/payments", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def process_payment(payment_request: PaymentRequest) -> PaymentResponse:
    logger.info(f"Processing payment: {payment_request.amount} {payment_request.currency}")

    try:
        response = await payment_service.process_payment(payment_request)
        logger.info(f"Payment processed successfully: {response.id}, status: {response.status}")
        return response
    except Exception as e:
        logger.error(f"Failed to process payment: {e}")
        raise






@app.get("/payments/{payment_id}", response_model=PaymentResponse)
async def get_payment_status(payment_id: str) -> PaymentResponse:
    logger.info(f"Getting payment status: {payment_id}")

    try:
        response = await payment_service.get_payment_status(payment_id)
        logger.info(f"Payment status retrieved successfully: {payment_id}")
        return response
    except Exception as e:
        logger.error(f"Failed to retrieve payment status {payment_id}: {e}")
        raise
