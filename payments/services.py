"""
Доменная логика платежей: лимиты по заказу, эквайринг через банк, согласование состояния.
Можно вызывать из REST, management-команд, Celery и т.д.
"""

from __future__ import annotations

import logging
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db import transaction
from django.db.models import F, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from orders.models import Order
from payments.bank_client import BankAPIClient
from payments.exceptions import BankAPIError, BankPaymentNotFound, ValidationError
from payments.models import Payment

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class PaymentService:
    def __init__(self, bank_client: BankAPIClient | None = None) -> None:
        self.bank = bank_client or BankAPIClient()

    @transaction.atomic
    def deposit(
        self,
        *,
        order: Order,
        amount: Decimal,
        payment_type: str,
    ) -> Payment:
        if amount <= 0:
            raise ValidationError("Сумма должна быть больше нуля")

        if payment_type not in (Payment.Type.CASH, Payment.Type.ACQUIRING):
            raise ValidationError("Неизвестный тип платежа")

        order = Order.objects.select_for_update().get(pk=order.pk)

        available = self._available_for_new_charge(order)
        if amount > available:
            raise ValidationError(
                f"Превышена сумма заказа: доступно {available}, запрошено {amount}"
            )

        if payment_type == Payment.Type.CASH:
            p = Payment.objects.create(
                order=order,
                payment_type=payment_type,
                amount=amount,
                state=Payment.State.COMPLETED,
            )
            order.refresh_payment_status()
            order.save(update_fields=["payment_status"])
            return p

        # ACQUIRING: сначала банк, затем запись (внешняя система может отказать)
        try:
            started = self.bank.acquiring_start(order.number, amount)
        except BankAPIError:
            raise

        p = Payment.objects.create(
            order=order,
            payment_type=payment_type,
            amount=amount,
            state=Payment.State.PENDING,
            bank_external_id=started.bank_payment_id,
        )

        # Состояние в банке могло уже измениться — сразу пробуем синхронизировать
        try:
            self.sync_acquiring_from_bank(p)
        except (BankAPIError, BankPaymentNotFound) as e:
            logger.info("acquiring sync after start: %s", e)

        p.refresh_from_db()
        return p

    @transaction.atomic
    def refund(self, payment: Payment, amount: Decimal) -> Payment:
        if amount <= 0:
            raise ValidationError("Сумма возврата должна быть больше нуля")

        payment = Payment.objects.select_for_update().select_related("order").get(pk=payment.pk)

        if payment.state != Payment.State.COMPLETED:
            raise ValidationError("Возврат возможен только по завершённому платежу")

        remaining = payment.amount - payment.refunded_amount
        if amount > remaining:
            raise ValidationError(f"Нельзя вернуть больше {remaining}")

        payment.refunded_amount += amount
        payment.save(update_fields=["refunded_amount"])

        order = Order.objects.select_for_update().get(pk=payment.order_id)
        order.refresh_payment_status()
        order.save(update_fields=["payment_status"])

        return payment

    @transaction.atomic
    def sync_acquiring_from_bank(self, payment: Payment) -> Payment:
        """
        Согласование с банком: обновить локальное состояние по acquiring_check.
        Вызывать вручную, по расписанию или после уведомлений (внешнее изменение допускается).
        """
        payment = Payment.objects.select_for_update().select_related("order").get(pk=payment.pk)

        if payment.payment_type != Payment.Type.ACQUIRING:
            raise ValidationError("Синхронизация с банком только для эквайринга")

        if not payment.bank_external_id:
            raise ValidationError("Нет bank_external_id")

        try:
            info = self.bank.acquiring_check(payment.bank_external_id)
        except BankPaymentNotFound:
            payment.state = Payment.State.FAILED
            payment.bank_last_status = "not_found"
            payment.save(update_fields=["state", "bank_last_status"])
            order = Order.objects.select_for_update().get(pk=payment.order_id)
            order.refresh_payment_status()
            order.save(update_fields=["payment_status"])
            return payment
        except BankAPIError:
            raise

        payment.bank_last_status = info.status
        paid_at = self._parse_paid_at(info.paid_at)

        status_lower = info.status.lower()
        if status_lower in ("completed", "success", "paid", "captured"):
            payment.state = Payment.State.COMPLETED
            if paid_at:
                payment.bank_paid_at = paid_at
        elif status_lower in ("failed", "cancelled", "canceled", "declined"):
            payment.state = Payment.State.FAILED
        else:
            payment.state = Payment.State.PENDING

        payment.save(
            update_fields=["state", "bank_last_status", "bank_paid_at"],
        )

        order = Order.objects.select_for_update().get(pk=payment.order_id)
        order.refresh_payment_status()
        order.save(update_fields=["payment_status"])

        return payment

    def _available_for_new_charge(self, order: Order) -> Decimal:
        committed = (
            Payment.objects.filter(order=order, state=Payment.State.COMPLETED).aggregate(
                total=Coalesce(Sum(F("amount") - F("refunded_amount")), Decimal("0"))
            )["total"]
        )
        pending_hold = (
            Payment.objects.filter(order=order, state=Payment.State.PENDING).aggregate(
                total=Coalesce(Sum("amount"), Decimal("0"))
            )["total"]
        )
        left = order.total_amount - committed - pending_hold
        return max(left, Decimal("0"))

    def _parse_paid_at(self, raw: str | None) -> datetime | None:
        if not raw:
            return None
        dt = parse_datetime(raw)
        if dt is None:
            return None
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt
