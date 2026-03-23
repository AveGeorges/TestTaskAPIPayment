from decimal import Decimal

from rest_framework import serializers

from orders.models import Order
from payments.models import Payment


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ("id", "number", "total_amount", "payment_status")


class PaymentSerializer(serializers.ModelSerializer):
    net_amount = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = (
            "id",
            "order",
            "payment_type",
            "amount",
            "refunded_amount",
            "net_amount",
            "state",
            "bank_external_id",
            "bank_last_status",
            "bank_paid_at",
        )
        read_only_fields = fields

    def get_net_amount(self, obj: Payment):
        return obj.net_amount


class DepositSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))
    payment_type = serializers.ChoiceField(choices=Payment.Type.choices)


class RefundSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))
