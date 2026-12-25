"""Automation/script trace tools."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, split_entity_id

_LOGGER = logging.getLogger(__name__)


def _normalize_key(domain: str | None, item_id: str | None, entity_id: str | None) -> tuple[str, str] | dict[str, str]:
    if entity_id:
        entity_id = entity_id.strip()
        if "." not in entity_id:
            return {"error": "entity_id must look like automation.xxx or script.xxx"}
        domain, item_id = split_entity_id(entity_id)
    domain = (domain or "").strip().lower()
    item_id = (item_id or "").strip()
    if domain not in {"automation", "script"}:
        return {"error": "domain must be automation or script"}
    if not item_id:
        return {"error": "item_id or entity_id is required"}
    if item_id.startswith(f"{domain}."):
        item_id = split_entity_id(item_id)[1]
    return domain, item_id


async def list_traces(
    hass: HomeAssistant,
    *,
    domain: str = "automation",
    item_id: str | None = None,
    entity_id: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """List recent traces for automations/scripts."""
    domain = (domain or "automation").strip().lower()
    if domain not in {"automation", "script"}:
        return {"error": "domain must be automation or script"}

    key = None
    if entity_id or item_id:
        normalized = _normalize_key(domain, item_id, entity_id)
        if isinstance(normalized, dict):
            return normalized
        domain, item_id = normalized
        key = f"{domain}.{item_id}"

    try:
        from homeassistant.components.trace.util import async_list_traces
    except ImportError:
        return {"error": "trace integration is not available"}

    if "trace" not in hass.config.components and "trace" not in hass.data:
        # Trace may still be available via data without being listed in components
        pass

    try:
        traces = await async_list_traces(hass, domain, key)
    except Exception as err:  # noqa: BLE001
        _LOGGER.exception("list_traces failed")
        return {"error": f"Failed to list traces: {err}"}

    limit = max(1, min(int(limit or 20), 50))
    # Newest first if timestamp present
    def _sort_key(item: dict[str, Any]) -> Any:
        return item.get("timestamp") or item.get("start") or item.get("last_step") or ""

    traces = sorted(traces or [], key=_sort_key, reverse=True)[:limit]
    return {
        "domain": domain,
        "item_id": item_id,
        "count": len(traces),
        "traces": traces,
    }


async def get_trace(
    hass: HomeAssistant,
    *,
    run_id: str,
    domain: str = "automation",
    item_id: str | None = None,
    entity_id: str | None = None,
) -> dict[str, Any]:
    """Get one automation/script trace by run_id."""
    run_id = (run_id or "").strip()
    if not run_id:
        return {"error": "run_id is required (from list_traces)"}

    normalized = _normalize_key(domain, item_id, entity_id)
    if isinstance(normalized, dict):
        return normalized
    domain, item_id = normalized
    key = f"{domain}.{item_id}"

    try:
        from homeassistant.components.trace.util import async_get_trace
    except ImportError:
        return {"error": "trace integration is not available"}

    try:
        trace = await async_get_trace(hass, key, run_id)
    except KeyError:
        return {"error": f"Trace not found for {key} run_id={run_id}"}
    except Exception as err:  # noqa: BLE001
        _LOGGER.exception("get_trace failed")
        return {"error": f"Failed to get trace: {err}"}

    # Keep response bounded for LLM context
    if isinstance(trace, dict):
        compact = {
            "key": key,
            "run_id": run_id,
            "state": trace.get("state"),
            "script_execution": trace.get("script_execution"),
            "timestamp": trace.get("timestamp"),
            "trigger": trace.get("trigger"),
            "error": trace.get("error"),
            "trace": trace.get("trace"),
            "config": trace.get("config"),
            "context": trace.get("context"),
        }
        return {"trace": compact}
    return {"trace": trace}
