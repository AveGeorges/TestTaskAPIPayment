from django.core.management.base import BaseCommand

from payments.bank_client import BankAPIClient
from payments.models import Payment
from payments.services import PaymentService


class Command(BaseCommand):
    help = "Синхронизировать все ожидающие эквайринг-платежи с bank.api (cron / ручной запуск)."

    def handle(self, *args, **options):
        qs = Payment.objects.filter(
            payment_type=Payment.Type.ACQUIRING,
            state=Payment.State.PENDING,
        )
        svc = PaymentService(bank_client=BankAPIClient())
        for p in qs:
            try:
                svc.sync_acquiring_from_bank(p)
                self.stdout.write(self.style.SUCCESS(f"synced payment id={p.pk}"))
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"payment id={p.pk}: {e}"))
