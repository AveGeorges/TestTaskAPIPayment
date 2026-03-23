from __future__ import annotations

from decimal import Decimal

from django.db import models

from orders.models import Order


class Payment(models.Model):
    """
    Единая модель платежа (наличные / эквайринг). Тип — поле, без отдельных подклассов.
    Операции deposit / refund делегируют в PaymentService (см. payments.services).
    """

    class Type(models.TextChoices):
        CASH = "cash", "Наличные"
        ACQUIRING = "acquiring", "Эквайринг"

    class State(models.TextChoices):
        PENDING = "pending", "Ожидает банк"
        COMPLETED = "completed", "Завершён"
        FAILED = "failed", "Отклонён"

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    payment_type = models.CharField(max_length=16, choices=Type.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    refunded_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    state = models.CharField(max_length=16, choices=State.choices, default=State.PENDING)

    bank_external_id = models.CharField(
        max_length=128,
        blank=True,
        null=True,
        unique=True,
        help_text="ID платежа в банке (acquiring_start)",
    )
    bank_last_status = models.CharField(max_length=64, blank=True, default="")
    bank_paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "платёж"
        verbose_name_plural = "платежи"
        indexes = [
            models.Index(fields=["order", "state"], name="payments_pay_order_state_idx"),
        ]

    def __str__(self) -> str:
        return f"Payment {self.pk} ({self.payment_type}) {self.amount}"

    @property
    def net_amount(self) -> Decimal:
        return self.amount - self.refunded_amount

    @classmethod
    def deposit(
        cls,
        order: Order,
        amount: Decimal,
        payment_type: str,
        *,
        bank_client=None,
    ) -> Payment:
        from payments.services import PaymentService

        return PaymentService(bank_client=bank_client).deposit(
            order=order, amount=amount, payment_type=payment_type
        )

    def refund(self, amount: Decimal, *, bank_client=None) -> Payment:
        from payments.services import PaymentService

        return PaymentService(bank_client=bank_client).refund(self, amount)
