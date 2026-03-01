import threading
from typing import Dict, Optional
from datetime import datetime

from .models import PaymentRecord, PaymentStatus
from .exceptions import PaymentNotFoundError


class PaymentRepository:

    def __init__(self):
        self._payments: Dict[str, PaymentRecord] = {}
        self._locks: Dict[str, threading.Lock] = {}
        self._locks_lock = threading.Lock()

    def create(self, payment_record: PaymentRecord) -> PaymentRecord:
        if not payment_record.id:
            raise ValueError("Payment ID cannot be empty")
        if payment_record.id in self._payments:
            raise ValueError(f"Payment with ID '{payment_record.id}' already exists")

        self._payments[payment_record.id] = payment_record
        return payment_record

    def get(self, payment_id: str) -> PaymentRecord:
        if payment_id not in self._payments:
            raise PaymentNotFoundError(f"Payment with ID '{payment_id}' not found")
        return self._payments[payment_id]





    def exists(self, payment_id: str) -> bool:
        return payment_id in self._payments

    def count(self) -> int:
        return len(self._payments)

    def clear(self):
        self._payments.clear()


# Global repository instance
repository = PaymentRepository()