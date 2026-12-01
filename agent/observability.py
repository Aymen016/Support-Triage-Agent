"""
Structured logs, request IDs and token metering.

- `configure_logging()` sends JSON lines to stderr (set LOG_FORMAT=text for plain
  lines, LOG_LEVEL to change verbosity). Every line carries the current request ID.
- `request_id_var` holds that ID. The API sets it per request from the
  `X-Request-ID` header or generates one, and echoes it back in the response.
- `MeteredLLM` wraps any `LLMClient` and counts tokens so every agent step can
  record what it cost, which the Runs screen and the logs both read.
- Cost is only reported if you give prices (LLM_PRICE_INPUT_PER_MTOK and
  LLM_PRICE_OUTPUT_PER_MTOK, USD per million tokens). Prices change, so none are
  hard-coded here.
"""
from __future__ import annotations

import contextvars
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Optional

from agent.llm_client import LLMClient, LLMResponse

LOGGER_NAME = "triage"

request_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("request_id", default=None)


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        payload.update(getattr(record, "fields", None) or {})
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging() -> logging.Logger:
    """Idempotent: safe to call from app startup and from scripts."""
    logger = logging.getLogger(LOGGER_NAME)
    if getattr(logger, "_triage_configured", False):
        return logger
    handler = logging.StreamHandler(sys.stderr)
    if os.environ.get("LOG_FORMAT", "json").lower() == "text":
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    else:
        handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    logger._triage_configured = True  # type: ignore[attr-defined]
    return logger


def log_event(event: str, level: int = logging.INFO, **fields) -> None:
    logging.getLogger(LOGGER_NAME).log(level, event, extra={"fields": fields})


def estimate_cost_usd(input_tokens: int, output_tokens: int) -> Optional[float]:
    """None unless both price variables are set."""
    price_in = os.environ.get("LLM_PRICE_INPUT_PER_MTOK")
    price_out = os.environ.get("LLM_PRICE_OUTPUT_PER_MTOK")
    if not price_in or not price_out:
        return None
    return round(input_tokens / 1e6 * float(price_in) + output_tokens / 1e6 * float(price_out), 6)


class MeteredLLM(LLMClient):
    """Counts the tokens of every call made through the wrapped client."""

    def __init__(self, inner: LLMClient):
        self.inner = inner
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls = 0

    def complete_json(self, system: str, user: str, max_tokens: int = 1024) -> LLMResponse:
        response = self.inner.complete_json(system=system, user=user, max_tokens=max_tokens)
        self.calls += 1
        self.input_tokens += response.input_tokens
        self.output_tokens += response.output_tokens
        return response
