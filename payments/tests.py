from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework.test import APITestCase

from orders.models import Order
from payments.bank_client import AcquiringCheckResult, AcquiringStartResult, BankAPIClient
from payments.exceptions import ValidationError
from payments.models import Payment
from payments.services import PaymentService


class CashPaymentTests(TestCase):
    def setUp(self):
        self.order = Order.objects.create(number="T-1", total_amount=Decimal("100.00"))

    def test_cash_deposit_updates_status(self):
        svc = PaymentService(bank_client=MagicMock())
        p = svc.deposit(
            order=self.order,
            amount=Decimal("40"),
            payment_type=Payment.Type.CASH,
        )
        self.order.refresh_from_db()
        self.assertEqual(p.state, Payment.State.COMPLETED)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PARTIAL)

    def test_cannot_exceed_order_total(self):
        svc = PaymentService(bank_client=MagicMock())
        svc.deposit(
            order=self.order,
            amount=Decimal("60"),
            payment_type=Payment.Type.CASH,
        )
        with self.assertRaises(ValidationError):
            svc.deposit(
                order=self.order,
                amount=Decimal("50"),
                payment_type=Payment.Type.CASH,
            )

    def test_refund(self):
        svc = PaymentService(bank_client=MagicMock())
        p = svc.deposit(
            order=self.order,
            amount=Decimal("100"),
            payment_type=Payment.Type.CASH,
        )
        svc.refund(p, Decimal("30"))
        p.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(p.refunded_amount, Decimal("30"))
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PARTIAL)


class AcquiringTests(TestCase):
    def setUp(self):
        self.order = Order.objects.create(number="T-2", total_amount=Decimal("200.00"))

    def _fake_client(self):
        client = MagicMock(spec=BankAPIClient)
        client.acquiring_start.return_value = AcquiringStartResult(bank_payment_id="bank-1")
        client.acquiring_check.return_value = AcquiringCheckResult(
            bank_payment_id="bank-1",
            amount=Decimal("50"),
            status="completed",
            paid_at="2025-01-01T12:00:00Z",
        )
        return client

    def test_acquiring_deposit_and_sync(self):
        svc = PaymentService(bank_client=self._fake_client())
        p = svc.deposit(
            order=self.order,
            amount=Decimal("50"),
            payment_type=Payment.Type.ACQUIRING,
        )
        p.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(p.state, Payment.State.COMPLETED)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PARTIAL)

    def test_pending_reserves_capacity(self):
        client = MagicMock(spec=BankAPIClient)
        client.acquiring_start.return_value = AcquiringStartResult(bank_payment_id="x")
        client.acquiring_check.return_value = AcquiringCheckResult(
            bank_payment_id="x",
            amount=Decimal("50"),
            status="pending",
            paid_at=None,
        )
        svc = PaymentService(bank_client=client)
        p = svc.deposit(order=self.order, amount=Decimal("50"), payment_type=Payment.Type.ACQUIRING)
        self.assertEqual(p.state, Payment.State.PENDING)
        with self.assertRaises(ValidationError):
            svc.deposit(
                order=self.order,
                amount=Decimal("151"),
                payment_type=Payment.Type.CASH,
            )


class PaymentAPITests(APITestCase):
    def setUp(self):
        self.order = Order.objects.create(number="API-1", total_amount=Decimal("100.00"))

    @patch("payments.views.BankAPIClient")
    def test_create_cash_payment(self, client_cls):
        client_cls.return_value = MagicMock()
        url = f"/api/orders/{self.order.pk}/payments/"
        r = self.client.post(
            url,
            {"amount": "100.00", "payment_type": "cash"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)
