"""Structured event telemetry: one JSON line per event, plus an optional HTTP collector.

Only identifiers belong in events — no usernames, message contents or payment secrets. Delivery
is best effort: a broken endpoint is logged as a warning and never breaks the bot.
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any
from urllib import request

logger = logging.getLogger(__name__)


class Telemetry:
    """Emit JSON events to the log (and, optionally, POST a copy to `endpoint`)."""

    def __init__(
        self,
        service: str,
        *,
        source: str = "telegram_bot",
        endpoint: str | None = None,
        log: logging.Logger | None = None,
        timeout: float = 2.0,
    ) -> None:
        self.service = service
        self.source = source
        self.endpoint = endpoint or None
        self.log = log or logger
        self.timeout = timeout

    def _post(self, payload: str) -> None:
        try:
            req = request.Request(
                self.endpoint,
                data=payload.encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with request.urlopen(req, timeout=self.timeout):
                pass
        except Exception as error:  # telemetry must never break the bot
            self.log.warning("Telemetry export to %s failed: %s", self.endpoint, error)

    def emit(self, event: str, **attributes: Any) -> None:
        """Write one event; `None` attributes are omitted."""
        record: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "source": self.source,
            "service.name": self.service,
        }
        record.update({key: value for key, value in attributes.items() if value is not None})
        payload = json.dumps(record, default=str, ensure_ascii=False)
        self.log.info(payload)
        if self.endpoint:
            threading.Thread(target=self._post, args=(payload,), daemon=True).start()
