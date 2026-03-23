from decimal import Decimal

from django.db import models


class Order(models.Model):
    """Заказ: сумма и агрегированный статус оплаты (обновляется сервисом платежей)."""

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Не оплачен"
        PARTIAL = "partial", "Частично оплачен"
        PAID = "paid", "Оплачен"

    number = models.CharField("номер заказа", max_length=64, unique=True, db_index=True)
    total_amount = models.DecimalField("сумма заказа", max_digits=14, decimal_places=2)
    payment_status = models.CharField(
        "статус оплаты",
        max_length=16,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )

    class Meta:
        verbose_name = "заказ"
        verbose_name_plural = "заказы"

    def __str__(self) -> str:
        return f"Order {self.number}"

    def refresh_payment_status(self) -> None:
        """Пересчитать статус по завершённым платежам (без сохранения)."""
        paid = self._committed_paid_amount()
        total = self.total_amount
        if paid <= Decimal("0"):
            self.payment_status = self.PaymentStatus.UNPAID
        elif paid < total:
            self.payment_status = self.PaymentStatus.PARTIAL
        else:
            self.payment_status = self.PaymentStatus.PAID

    def _committed_paid_amount(self) -> Decimal:
        from django.db.models import Sum, F

        agg = self.payments.filter(state="completed").aggregate(
            s=Sum(F("amount") - F("refunded_amount"))
        )["s"]
        return agg or Decimal("0")
