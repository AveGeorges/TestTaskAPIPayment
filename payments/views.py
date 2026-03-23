from __future__ import annotations

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from orders.models import Order
from payments.bank_client import BankAPIClient
from payments.exceptions import BankAPIError, BankPaymentNotFound, PaymentServiceError, ValidationError
from payments.models import Payment
from payments.serializers import (
    DepositSerializer,
    OrderSerializer,
    PaymentSerializer,
    RefundSerializer,
)
from payments.services import PaymentService


def _handle_service_error(exc: Exception) -> Response | None:
    if isinstance(exc, ValidationError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, BankPaymentNotFound):
        return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
    if isinstance(exc, BankAPIError):
        return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
    if isinstance(exc, PaymentServiceError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return None


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Order.objects.all().order_by("id")
    serializer_class = OrderSerializer

    @action(detail=True, methods=["post"], url_path="payments")
    def create_payment(self, request, pk=None):
        order = self.get_object()
        ser = DepositSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        service = PaymentService(bank_client=BankAPIClient())
        try:
            p = service.deposit(
                order=order,
                amount=ser.validated_data["amount"],
                payment_type=ser.validated_data["payment_type"],
            )
        except Exception as e:
            err = _handle_service_error(e)
            if err is not None:
                return err
            raise
        return Response(PaymentSerializer(p).data, status=status.HTTP_201_CREATED)


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Payment.objects.all().select_related("order").order_by("id")
    serializer_class = PaymentSerializer

    @action(detail=True, methods=["post"], url_path="refund")
    def refund(self, request, pk=None):
        payment = self.get_object()
        ser = RefundSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        service = PaymentService(bank_client=BankAPIClient())
        try:
            p = service.refund(payment, ser.validated_data["amount"])
        except Exception as e:
            err = _handle_service_error(e)
            if err is not None:
                return err
            raise
        return Response(PaymentSerializer(p).data)

    @action(detail=True, methods=["post"], url_path="sync_bank")
    def sync_bank(self, request, pk=None):
        payment = self.get_object()
        service = PaymentService(bank_client=BankAPIClient())
        try:
            p = service.sync_acquiring_from_bank(payment)
        except Exception as e:
            err = _handle_service_error(e)
            if err is not None:
                return err
            raise
        return Response(PaymentSerializer(p).data)
