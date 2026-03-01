class PaymentGatewayError(Exception):
    pass


class ValidationError(PaymentGatewayError):
    pass


class PaymentNotFoundError(PaymentGatewayError):
    pass


class InvalidStateTransitionError(PaymentGatewayError):
    pass


class DuplicateRequestError(PaymentGatewayError):
    def __init__(self, message: str, payment_id: str = None):
        super().__init__(message)
        self.payment_id = payment_id


class BankError(PaymentGatewayError):
    pass


class BankUnavailableError(BankError):
    pass


class BankBadRequestError(BankError):
    pass