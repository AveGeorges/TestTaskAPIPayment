from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from urllib.parse import urljoin

import requests
from django.conf import settings

from payments.exceptions import BankAPIError, BankPaymentNotFound

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AcquiringStartResult:
    bank_payment_id: str


@dataclass(frozen=True)
class AcquiringCheckResult:
    bank_payment_id: str
    amount: Decimal
    status: str
    paid_at: str | None


class BankAPIClient:
    """HTTP-клиент с таймаутами и явной обработкой сетевых сбоев."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = (base_url or getattr(settings, "BANK_API_BASE_URL", "")).rstrip("/") + "/"
        self.timeout = timeout if timeout is not None else float(
            getattr(settings, "BANK_API_TIMEOUT", 15)
        )
        self._session = session or requests.Session()

    def acquiring_start(self, order_number: str, amount: Decimal) -> AcquiringStartResult:
        """
        bank.api/acquiring_start — JSON: номер заказа, сумма.
        Успех: уникальный ID в банке; иначе строка ошибки (в теле ответа).
        """
        url = urljoin(self.base_url, "bank.api/acquiring_start")
        payload: dict[str, Any] = {
            "order_number": order_number,
            "amount": str(amount),
        }
        try:
            resp = self._session.post(
                url,
                json=payload,
                timeout=self.timeout,
                headers={"Accept": "application/json"},
            )
        except requests.RequestException as e:
            logger.warning("bank acquiring_start network error: %s", e)
            raise BankAPIError(f"Сеть/банк недоступен: {e}") from e

        data = self._parse_json(resp)
        if resp.status_code >= 400:
            raise BankAPIError(self._error_message(data, resp))

        if data.get("error"):
            raise BankAPIError(str(data["error"]))

        bank_id = data.get("bank_payment_id") or data.get("payment_id")
        if not bank_id:
            raise BankAPIError("Банк не вернул идентификатор платежа")

        return AcquiringStartResult(bank_payment_id=str(bank_id))

    def acquiring_check(self, bank_payment_id: str) -> AcquiringCheckResult:
        """
        bank.api/acquiring_check — по ID платежа в банке.
        Возвращает данные платежа или ошибку «платеж не найден».
        """
        url = urljoin(self.base_url, "bank.api/acquiring_check")
        payload = {"bank_payment_id": bank_payment_id}
        try:
            resp = self._session.post(
                url,
                json=payload,
                timeout=self.timeout,
                headers={"Accept": "application/json"},
            )
        except requests.RequestException as e:
            logger.warning("bank acquiring_check network error: %s", e)
            raise BankAPIError(f"Сеть/банк недоступен: {e}") from e

        data = self._parse_json(resp)

        if resp.status_code == 404:
            raise BankPaymentNotFound("платеж не найден")

        err = (data.get("error") or data.get("message") or "").lower()
        if "не найден" in err or "not found" in err:
            raise BankPaymentNotFound("платеж не найден")

        if resp.status_code >= 400:
            raise BankAPIError(self._error_message(data, resp))

        if data.get("error"):
            raise BankAPIError(str(data["error"]))

        bid = data.get("bank_payment_id") or bank_payment_id
        amt = data.get("amount")
        status = data.get("status") or ""
        paid_at = data.get("paid_at") or data.get("paid_at_iso")

        if amt is None:
            raise BankAPIError("Банк не вернул сумму платежа")

        return AcquiringCheckResult(
            bank_payment_id=str(bid),
            amount=Decimal(str(amt)),
            status=str(status),
            paid_at=str(paid_at) if paid_at else None,
        )

    def _parse_json(self, resp: requests.Response) -> dict[str, Any]:
        try:
            out = resp.json()
            if isinstance(out, dict):
                return out
            return {"_raw": out}
        except ValueError:
            text = (resp.text or "")[:500]
            logger.warning("bank non-JSON response: %s", text)
            raise BankAPIError("Банк вернул не-JSON ответ") from None

    def _error_message(self, data: dict[str, Any], resp: requests.Response) -> str:
        if data.get("error"):
            return str(data["error"])
        if data.get("message"):
            return str(data["message"])
        return f"HTTP {resp.status_code}"
