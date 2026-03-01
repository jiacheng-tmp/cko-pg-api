"""
In-memory payment repository.

This implements a simple repository pattern for storing and retrieving payments.
Since no real database is required, we use an in-memory dictionary.
"""
import uuid
from typing import Dict, Optional
from datetime import datetime

from .models import PaymentRecord, PaymentStatus
from .exceptions import PaymentNotFoundError


class PaymentRepository:
    """In-memory payment repository."""

    def __init__(self):
        self._payments: Dict[str, PaymentRecord] = {}

    def create(self, payment_record: PaymentRecord) -> PaymentRecord:
        """
        Store a payment record.

        Args:
            payment_record: The payment record to store

        Returns:
            The stored payment record (with ID if not already set)
        """
        # Generate ID if not provided
        if not payment_record.id:
            payment_record.id = str(uuid.uuid4())

        self._payments[payment_record.id] = payment_record
        return payment_record

    def get(self, payment_id: str) -> PaymentRecord:
        """
        Retrieve a payment record by ID.

        Args:
            payment_id: The payment ID to retrieve

        Returns:
            The payment record

        Raises:
            PaymentNotFoundError: If payment ID is not found
        """
        if payment_id not in self._payments:
            raise PaymentNotFoundError(f"Payment with ID '{payment_id}' not found")
        return self._payments[payment_id]

    def update_status(
        self, payment_id: str, status: PaymentStatus, authorization_code: Optional[str] = None
    ) -> PaymentRecord:
        """
        Update payment status and optional authorization code.

        Args:
            payment_id: The payment ID to update
            status: New payment status
            authorization_code: Optional authorization code from bank

        Returns:
            Updated payment record

        Raises:
            PaymentNotFoundError: If payment ID is not found
        """
        if payment_id not in self._payments:
            raise PaymentNotFoundError(f"Payment with ID '{payment_id}' not found")

        payment = self._payments[payment_id]
        payment.status = status
        if authorization_code:
            payment.authorization_code = authorization_code

        return payment

    def exists(self, payment_id: str) -> bool:
        """Check if a payment ID exists in the repository."""
        return payment_id in self._payments

    def count(self) -> int:
        """Get the total number of stored payments."""
        return len(self._payments)

    def clear(self):
        """Clear all payments (mainly for testing)."""
        self._payments.clear()


# Global repository instance
repository = PaymentRepository()