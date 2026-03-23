class PaymentServiceError(Exception):
    """Базовая ошибка доменных операций с платежами."""


class ValidationError(PaymentServiceError):
    """Некорректные входные данные или нарушение бизнес-правил."""


class BankAPIError(PaymentServiceError):
    """Ошибка или нестандартный ответ внешнего API банка."""


class BankPaymentNotFound(BankAPIError):
    """Платёж в банке не найден (acquiring_check)."""
