from decimal import Decimal

from django.core.management.base import BaseCommand

from orders.models import Order


class Command(BaseCommand):
    help = "Создать демо-заказы (идемпотентно по номеру)."

    def handle(self, *args, **options):
        demo = [
            ("ORD-1001", Decimal("1500.00")),
            ("ORD-1002", Decimal("999.50")),
        ]
        for number, total in demo:
            obj, created = Order.objects.get_or_create(
                number=number,
                defaults={"total_amount": total},
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Создан заказ {number}"))
            else:
                self.stdout.write(f"Уже есть {number}")
