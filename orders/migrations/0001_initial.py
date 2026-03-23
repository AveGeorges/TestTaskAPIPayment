# Generated manually for reproducible setup

from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Order",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("number", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="номер заказа")),
                ("total_amount", models.DecimalField(decimal_places=2, max_digits=14, verbose_name="сумма заказа")),
                (
                    "payment_status",
                    models.CharField(
                        choices=[("unpaid", "Не оплачен"), ("partial", "Частично оплачен"), ("paid", "Оплачен")],
                        default="unpaid",
                        max_length=16,
                        verbose_name="статус оплаты",
                    ),
                ),
            ],
            options={
                "verbose_name": "заказ",
                "verbose_name_plural": "заказы",
            },
        ),
    ]
