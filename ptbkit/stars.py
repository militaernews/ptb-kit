"""Telegram Stars payments: signed invoice payloads and pre-checkout validation.

Telegram Stars use currency `XTR` and an empty provider token. Bots usually need the same three
checks on every payment: is this payload ours, is the currency/amount what we asked for, and is the
buyer the user we invoiced. `Stars` bundles those into a small, testable object; `send_invoice`
and `payment` are the only parts that touch python-telegram-bot.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass
from typing import Any

CURRENCY = "XTR"


@dataclass(frozen=True)
class StarsData:
    """The information a bot encoded in an invoice payload."""

    kind: str
    amount: int
    user_id: int = 0
    reference: str = ""


@dataclass(frozen=True)
class StarsPayment:
    """The fields of `message.successful_payment` that matter for bookkeeping."""

    payload: str
    currency: str
    total_amount: int
    charge_id: str = ""
    provider_charge_id: str = ""


class Stars:
    """Build and verify invoice payloads.

    With a `secret`, payloads carry a timestamp and HMAC signature, and `ttl` limits their age.
    Without one they are plain `prefix:kind:amount:user_id[:reference]` strings, which is the
    format several bots already use. `user_id=0` marks a public invoice link that anyone may pay.
    """

    def __init__(
        self,
        prefix: str = "pay",
        secret: str | bytes | None = None,
        ttl: int = 0,
    ) -> None:
        if not prefix or ":" in prefix:
            raise ValueError("prefix must be a non-empty string without ':'")
        self.prefix = prefix
        self.secret = secret.encode() if isinstance(secret, str) else secret
        self.ttl = ttl

    def _sign(self, body: str, timestamp: str) -> str:
        assert self.secret is not None
        message = f"{body}:{timestamp}".encode()
        return hmac.new(self.secret, message, hashlib.sha256).hexdigest()[:16]

    def payload(self, kind: str, amount: int, user_id: int = 0, reference: str = "") -> str:
        """A payload for `bot.send_invoice`; `reference` must not contain ':'."""
        if any(":" in str(value) for value in (kind, reference)):
            raise ValueError("kind and reference must not contain ':'")
        amount, user_id = int(amount), int(user_id)
        if amount <= 0 or user_id < 0:
            raise ValueError("amount must be positive and user_id non-negative")
        body = ":".join((self.prefix, str(kind), str(amount), str(user_id), str(reference)))
        if not self.secret:
            return body.rstrip(":")
        timestamp = str(int(time.time()))
        return f"{body}:{timestamp}:{self._sign(body, timestamp)}"

    def parse(self, payload: str | None) -> StarsData | None:
        """Decode a payload, or None when it is not ours, expired or badly signed."""
        parts = (payload or "").split(":")
        if len(parts) < 4 or parts[0] != self.prefix:
            return None
        if not parts[2].isdigit() or not parts[3].isdigit():
            return None
        if not self.secret and len(parts) > 5:
            return None  # a signed payload cannot be verified by an unsigned verifier
        reference, timestamp, signature = (parts + ["", "", ""])[4:7]
        if self.secret:
            if not timestamp.isdigit() or not signature:
                return None
            if not hmac.compare_digest(signature, self._sign(":".join(parts[:5]), timestamp)):
                return None
            if self.ttl and time.time() - int(timestamp) > self.ttl:
                return None
        return StarsData(parts[1], int(parts[2]), int(parts[3]), reference)

    def check(
        self,
        payload: str | None,
        *,
        currency: str,
        total_amount: int,
        user_id: int | None = None,
    ) -> str | None:
        """A pre-checkout error reason, or None when the payment may go ahead."""
        data = self.parse(payload)
        if data is None:
            return "bad_payload"
        if currency != CURRENCY:
            return "wrong_currency"
        if total_amount != data.amount:
            return "wrong_amount"
        if user_id is not None and data.user_id not in (0, user_id):
            return "wrong_user"
        return None

    def check_precheckout(self, query: Any) -> str | None:
        """`check` for a `PreCheckoutQuery`."""
        return self.check(
            getattr(query, "invoice_payload", None),
            currency=getattr(query, "currency", ""),
            total_amount=getattr(query, "total_amount", 0),
            user_id=getattr(getattr(query, "from_user", None), "id", None),
        )

    async def send_invoice(
        self,
        bot: Any,
        chat_id: int,
        *,
        title: str,
        description: str,
        amount: int,
        kind: str,
        user_id: int = 0,
        reference: str = "",
        label: str | None = None,
    ) -> Any:
        """Send a Stars invoice; `provider_token=""` is what makes it a Stars payment."""
        from telegram import LabeledPrice

        return await bot.send_invoice(
            chat_id=chat_id,
            title=title,
            description=description,
            payload=self.payload(kind, amount, user_id, reference),
            provider_token="",
            currency=CURRENCY,
            prices=[LabeledPrice(label or title, amount)],
        )


def payment(update: Any) -> StarsPayment | None:
    """The `successful_payment` of an update, or None when it is not a payment."""
    paid = getattr(getattr(update, "message", None), "successful_payment", None)
    if paid is None:
        return None
    return StarsPayment(
        payload=getattr(paid, "invoice_payload", ""),
        currency=getattr(paid, "currency", ""),
        total_amount=getattr(paid, "total_amount", 0),
        charge_id=getattr(paid, "telegram_payment_charge_id", ""),
        provider_charge_id=getattr(paid, "provider_payment_charge_id", ""),
    )
