"""
Data models for the Payment Gateway API.
"""
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator, ConfigDict


class PaymentStatus(str, Enum):
    AUTHORIZED = "Authorized"
    DECLINED = "Declined"
    REJECTED = "Rejected"


class PaymentRequest(BaseModel):
    model_config = ConfigDict(str_to_upper=True)

    card_number: str
    expiry_month: int
    expiry_year: int
    currency: str
    amount: int
    cvv: str

    @field_validator('card_number')
    @classmethod
    def validate_card_number(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError('Card number must contain only numeric characters')
        if not (14 <= len(v) <= 19):
            raise ValueError('Card number must be between 14 and 19 digits')
        return v

    @field_validator('expiry_month')
    @classmethod
    def validate_expiry_month(cls, v: int) -> int:
        if not (1 <= v <= 12):
            raise ValueError('Expiry month must be between 1 and 12')
        return v

    @field_validator('expiry_year')
    @classmethod
    def validate_expiry_year(cls, v: int, info) -> int:
        current_year = datetime.now().year
        if v < current_year:
            raise ValueError('Expiry year must be in the future')

        # Check combined month/year if month is available
        data = info.data
        if 'expiry_month' in data:
            month = data['expiry_month']
            # Compare first day of expiry month to first day of current month
            expiry_date = datetime(v, month, 1)
            current_date = datetime.now()
            # Get first day of current month for comparison
            current_month_start = datetime(current_date.year, current_date.month, 1)
            if expiry_date < current_month_start:
                raise ValueError('Card expiry date must be in the future')

        return v

    @field_validator('currency')
    @classmethod
    def validate_currency(cls, v: str) -> str:
        supported_currencies = {'GBP', 'USD', 'EUR'}
        if v.upper() not in supported_currencies:
            raise ValueError(f'Currency must be one of: {", ".join(sorted(supported_currencies))}')
        return v.upper()

    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v: int) -> int:
        if v <= 0:
            raise ValueError('Amount must be positive')
        return v

    @field_validator('cvv')
    @classmethod
    def validate_cvv(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError('CVV must contain only numeric characters')
        if not (3 <= len(v) <= 4):
            raise ValueError('CVV must be 3 or 4 digits')
        return v


class PaymentResponse(BaseModel):
    id: str
    status: PaymentStatus
    last_four_card_digits: str
    expiry_month: int
    expiry_year: int
    currency: str
    amount: int


class BankRequest(BaseModel):
    card_number: str
    expiry_date: str  # Format: "MM/YYYY"
    currency: str
    amount: int
    cvv: str


class BankResponse(BaseModel):
    """Response from bank simulator."""
    authorized: bool
    authorization_code: str = ""


# Internal schemas for storage
class PaymentRecord(BaseModel):
    id: str
    card_number: str  # Full card number (stored internally only)
    last_four_digits: str
    expiry_month: int
    expiry_year: int
    currency: str
    amount: int
    cvv: str  # For completeness, though typically not stored long-term
    status: PaymentStatus
    authorization_code: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)