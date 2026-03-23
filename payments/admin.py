from django.contrib import admin

from payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order",
        "payment_type",
        "amount",
        "refunded_amount",
        "state",
        "bank_external_id",
    )
    list_filter = ("payment_type", "state")
    raw_id_fields = ("order",)
