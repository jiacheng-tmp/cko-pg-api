"""
Custom exceptions for the Payment Gateway API.
"""


class PaymentGatewayError(Exception):
    pass


class ValidationError(PaymentGatewayError):
    pass


class PaymentNotFoundError(PaymentGatewayError):
    pass


class BankError(PaymentGatewayError):
    pass


class BankUnavailableError(BankError):
    pass


class BankBadRequestError(BankError):
    pass