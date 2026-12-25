"""Log helpers for Assist diagnostics tools."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.httpx_client import get_async_client

_LOGGER = logging.getLogger(__name__)

_SYSTEM_LOG_DOMAIN = "system_log"
_SENSITIVE_RE = re.compile(
    r"(?i)(api[_-]?key|authorization|bearer|token|password|secret)\s*[:=]\s*([^\s,;]+)"
)


def _redact(text: str) -> str:
    """Mask obvious secrets in log text."""
    if not text:
        return text
    return _SENSITIVE_RE.sub(r"\1=***", text)


def _fmt_ts(ts: float | None) -> str | None:
    if ts is None:
        return None
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OSError):
        return str(ts)


def get_ha_system_logs(
    hass: HomeAssistant,
    *,
    level: str | None = None,
    search: str | None = None,
    limit: int = 30,
) -> dict[str, Any]:
    """Return recent HA system_log entries (warnings/errors)."""
    limit = max(1, min(int(limit or 30), 100))
    level_filter = (level or "").strip().upper()
    search_q = (search or "").strip().lower()

    handler = hass.data.get(_SYSTEM_LOG_DOMAIN)
    if handler is None:
        return {
            "source": "home_assistant",
            "entries": [],
            "error": (
                "system_log is not available. Ensure the System Log integration "
                "is enabled (default in Home Assistant)."
            ),
        }

    try:
        records = handler.records.to_list()
    except Exception as err:  # noqa: BLE001
        _LOGGER.exception("Failed reading system_log")
        return {"source": "home_assistant", "entries": [], "error": str(err)}

    entries: list[dict[str, Any]] = []
    for rec in records:
        rec_level = str(rec.get("level", "")).upper()
        if level_filter and level_filter not in ("ALL", "*") and rec_level != level_filter:
            continue

        messages = rec.get("message") or []
        if isinstance(messages, str):
            messages = [messages]
        message_text = " | ".join(str(m) for m in messages)
        haystack = " ".join(
            [
                message_text,
                str(rec.get("name", "")),
                str(rec.get("exception", "")),
                str(rec.get("source", "")),
            ]
        ).lower()
        if search_q and search_q not in haystack:
            continue

        entries.append(
            {
                "level": rec_level,
                "name": rec.get("name"),
                "message": _redact(message_text),
                "source": rec.get("source"),
                "count": rec.get("count", 1),
                "timestamp": _fmt_ts(rec.get("timestamp")),
                "exception": _redact(str(rec.get("exception") or ""))[:2000] or None,
            }
        )
        if len(entries) >= limit:
            break

    return {
        "source": "home_assistant",
        "count": len(entries),
        "note": (
            "Home Assistant system_log stores recent WARNING/ERROR entries only "
            "(not full debug history)."
        ),
        "entries": entries,
    }


async def get_bridge_logs(
    hass: HomeAssistant,
    *,
    base_url: str,
    api_key: str = "",
    level: str | None = None,
    search: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Fetch recent HASSAI Bridge ring-buffer logs via /api/logs."""
    limit = max(1, min(int(limit or 50), 200))
    level_filter = (level or "ALL").strip().upper() or "ALL"
    search_q = (search or "").strip()

    client = get_async_client(hass)
    headers: dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    params = {"limit": limit, "level": level_filter}
    if search_q:
        params["search"] = search_q

    try:
        resp = await client.get(
            f"{base_url.rstrip('/')}/api/logs",
            headers=headers,
            params=params,
            timeout=15.0,
        )
    except Exception as err:  # noqa: BLE001
        return {
            "source": "hassai_bridge",
            "entries": [],
            "error": f"Failed to reach bridge /api/logs: {err}",
        }

    if resp.status_code in (401, 403):
        return {
            "source": "hassai_bridge",
            "entries": [],
            "error": (
                "Bridge rejected log access (auth required). "
                "Configure the same API key in the HASSAI Bridge integration."
            ),
        }
    if resp.status_code >= 400:
        return {
            "source": "hassai_bridge",
            "entries": [],
            "error": f"Bridge /api/logs returned HTTP {resp.status_code}",
        }

    try:
        raw = resp.json()
    except Exception as err:  # noqa: BLE001
        return {
            "source": "hassai_bridge",
            "entries": [],
            "error": f"Invalid JSON from bridge logs: {err}",
        }

    if not isinstance(raw, list):
        return {
            "source": "hassai_bridge",
            "entries": [],
            "error": "Unexpected bridge logs payload",
        }

    entries = []
    for item in raw[-limit:]:
        if not isinstance(item, dict):
            continue
        entries.append(
            {
                "level": item.get("level"),
                "time": item.get("time") or item.get("timestamp"),
                "logger": item.get("logger") or item.get("name"),
                "message": _redact(str(item.get("msg") or item.get("message") or "")),
            }
        )

    return {
        "source": "hassai_bridge",
        "count": len(entries),
        "entries": entries,
    }
