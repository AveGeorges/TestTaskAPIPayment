"""
Локальный заглушечный bank.api только для Docker/разработки.
По заданию реальный банк не реализуется — это стенд для проверки HTTP-клиента.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)

# in-memory: bank_payment_id -> record
_STORE: dict[str, dict] = {}


@app.post("/bank.api/acquiring_start")
def acquiring_start():
    data = request.get_json(silent=True) or {}
    order_number = data.get("order_number")
    amount = data.get("amount")
    if not order_number or amount is None:
        return jsonify({"error": "order_number и amount обязательны"}), 400
    pid = str(uuid.uuid4())
    _STORE[pid] = {
        "order_number": order_number,
        "amount": amount,
        "status": "pending",
        "paid_at": None,
    }
    return jsonify({"bank_payment_id": pid})


@app.post("/bank.api/acquiring_check")
def acquiring_check():
    data = request.get_json(silent=True) or {}
    pid = data.get("bank_payment_id")
    if not pid or pid not in _STORE:
        return jsonify({"error": "платеж не найден"}), 404
    rec = _STORE[pid]
    # Имитация: банк переводит платёж в успех при первой проверке (для демо в Docker)
    if rec["status"] == "pending":
        rec["status"] = "completed"
        rec["paid_at"] = datetime.now(timezone.utc).isoformat()
    return jsonify(
        {
            "bank_payment_id": pid,
            "amount": rec["amount"],
            "status": rec["status"],
            "paid_at": rec["paid_at"],
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
