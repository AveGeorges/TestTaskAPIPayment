from decimal import Decimal
from unittest.mock import MagicMock

from django.core.management.base import BaseCommand
from django.db import transaction

from orders.models import Order
from payments.bank_client import BankAPIClient
from payments.models import Payment
from payments.services import PaymentService


class Command(BaseCommand):
    help = "Тестовые заказы и платежи (cash через сервис; эквайринг-заготовка в БД)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-payments",
            action="store_true",
            help="Удалить платежи по ORD-DEMO-* и пересоздать сценарии",
        )

    def handle(self, *args, **options):
        reset = options["reset_payments"]
        spec = [
            ("ORD-DEMO-01", Decimal("1000.00")),
            ("ORD-DEMO-02", Decimal("500.00")),
            ("ORD-DEMO-03", Decimal("750.00")),
        ]

        with transaction.atomic():
            for number, total in spec:
                Order.objects.get_or_create(number=number, defaults={"total_amount": total})

            if reset:
                nums = [n for n, _ in spec]
                Payment.objects.filter(order__number__in=nums).delete()
                for o in Order.objects.filter(number__in=nums):
                    o.refresh_payment_status()
                    o.save(update_fields=["payment_status"])

            mock_bank = MagicMock(spec=BankAPIClient)
            svc = PaymentService(bank_client=mock_bank)

            o2 = Order.objects.get(number="ORD-DEMO-02")
            if not o2.payments.exists():
                svc.deposit(order=o2, amount=Decimal("500.00"), payment_type=Payment.Type.CASH)
                self.stdout.write(self.style.SUCCESS("ORD-DEMO-02: оплачен наличными полностью"))

            o3 = Order.objects.get(number="ORD-DEMO-03")
            if not o3.payments.exists():
                p = svc.deposit(order=o3, amount=Decimal("500.00"), payment_type=Payment.Type.CASH)
                svc.refund(p, Decimal("100.00"))
                self.stdout.write(self.style.SUCCESS("ORD-DEMO-03: cash 500, возврат 100"))

            o1 = Order.objects.get(number="ORD-DEMO-01")
            if not o1.payments.filter(
                payment_type=Payment.Type.ACQUIRING, state=Payment.State.PENDING
            ).exists():
                Payment.objects.create(
                    order=o1,
                    payment_type=Payment.Type.ACQUIRING,
                    amount=Decimal("200.00"),
                    state=Payment.State.PENDING,
                    bank_external_id="demo-bank-id-1",
                    bank_last_status="pending",
                )
                o1.refresh_payment_status()
                o1.save(update_fields=["payment_status"])
                self.stdout.write(
                    "ORD-DEMO-01: PENDING эквайринг в БД — для реального sync нужен id из mock-bank"
                )

        self.stdout.write(self.style.SUCCESS("Готово. Смотрите GET /api/orders/"))