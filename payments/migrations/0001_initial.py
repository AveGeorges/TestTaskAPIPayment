# Generated manually for reproducible setup

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("orders", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Payment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "payment_type",
                    models.CharField(
                        choices=[("cash", "Наличные"), ("acquiring", "Эквайринг")],
                        max_length=16,
                    ),
                ),
                ("amount", models.DecimalField(decimal_places=2, max_digits=14)),
                ("refunded_amount", models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                (
                    "state",
                    models.CharField(
                        choices=[
                            ("pending", "Ожидает банк"),
                            ("completed", "Завершён"),
                            ("failed", "Отклонён"),
                        ],
                        default="pending",
                        max_length=16,
                    ),
                ),
                ("bank_external_id", models.CharField(blank=True, help_text="ID платежа в банке (acquiring_start)", max_length=128, null=True, unique=True)),
                ("bank_last_status", models.CharField(blank=True, default="", max_length=64)),
                ("bank_paid_at", models.DateTimeField(blank=True, null=True)),
                (
                    "order",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="payments",
                        to="orders.order",
                    ),
                ),
            ],
            options={
                "verbose_name": "платёж",
                "verbose_name_plural": "платежи",
            },
        ),
        migrations.AddIndex(
            model_name="payment",
            index=models.Index(
                fields=["order", "state"],
                name="payments_pay_order_state_idx",
            ),
        ),
    ]
