"""Recorder history and statistics tools."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util

from .tool_utils import parse_time

_LOGGER = logging.getLogger(__name__)


def _serialize_state(state: State | dict[str, Any]) -> dict[str, Any]:
    if isinstance(state, dict):
        return {
            "state": state.get("state") or state.get("s"),
            "last_changed": state.get("last_changed") or state.get("lc") or state.get("lu"),
            "attributes": state.get("attributes") or state.get("a"),
        }
    return {
        "state": state.state,
        "last_changed": state.last_changed.isoformat() if state.last_changed else None,
        "last_updated": state.last_updated.isoformat() if state.last_updated else None,
        "attributes": {
            k: v
            for k, v in (state.attributes or {}).items()
            if k in {"friendly_name", "unit_of_measurement", "device_class", "icon"}
        },
    }


async def get_history(
    hass: HomeAssistant,
    *,
    entity_ids: list[str] | str | None = None,
    start: str | None = None,
    end: str | None = None,
    limit_per_entity: int = 50,
    significant_changes_only: bool = True,
) -> dict[str, Any]:
    """Return recent state history for entities."""
    if isinstance(entity_ids, str):
        entity_ids = [entity_ids]
    entity_ids = [e.strip() for e in (entity_ids or []) if e and str(e).strip()]
    if not entity_ids:
        return {"error": "entity_ids is required (one or more entity_id values)"}
    if len(entity_ids) > 10:
        return {"error": "Maximum 10 entity_ids per history request"}

    try:
        start_dt = parse_time(start, default_hours=24)
        end_dt = parse_time(end) if end else dt_util.now()
    except ValueError as err:
        return {"error": str(err)}
    if start_dt >= end_dt:
        return {"error": "start must be before end"}

    limit_per_entity = max(1, min(int(limit_per_entity or 50), 200))

    try:
        from homeassistant.components.recorder import get_instance
        from homeassistant.components.recorder.history import get_significant_states
    except ImportError:
        return {"error": "recorder integration is not available"}

    if "recorder" not in hass.config.components:
        return {"error": "recorder is not enabled in Home Assistant"}

    instance = get_instance(hass)

    def _fetch() -> dict[str, list]:
        return get_significant_states(
            hass,
            start_dt,
            end_dt,
            entity_ids=entity_ids,
            significant_changes_only=significant_changes_only,
            minimal_response=True,
            no_attributes=False,
        )

    try:
        raw = await instance.async_add_executor_job(_fetch)
    except Exception as err:  # noqa: BLE001
        _LOGGER.exception("History fetch failed")
        return {"error": f"History fetch failed: {err}"}

    history: dict[str, list[dict[str, Any]]] = {}
    for entity_id, states in (raw or {}).items():
        serialized = [_serialize_state(s) for s in states]
        if len(serialized) > limit_per_entity:
            serialized = serialized[-limit_per_entity:]
        history[entity_id] = serialized

    return {
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "entity_ids": entity_ids,
        "history": history,
    }


async def get_statistics(
    hass: HomeAssistant,
    *,
    entity_ids: list[str] | str | None = None,
    start: str | None = None,
    end: str | None = None,
    period: str = "hour",
    types: list[str] | None = None,
) -> dict[str, Any]:
    """Return long-term statistics (mean/min/max/sum/change)."""
    if isinstance(entity_ids, str):
        entity_ids = [entity_ids]
    entity_ids = [e.strip() for e in (entity_ids or []) if e and str(e).strip()]
    if not entity_ids:
        return {"error": "entity_ids is required"}
    if len(entity_ids) > 10:
        return {"error": "Maximum 10 entity_ids per statistics request"}

    period = (period or "hour").lower()
    if period not in {"5minute", "hour", "day", "week", "month", "year"}:
        return {"error": f"Invalid period: {period}"}

    type_list = types or ["mean", "min", "max", "sum", "change"]
    if isinstance(type_list, str):
        type_list = [type_list]
    type_set = {t.lower() for t in type_list}
    allowed = {"change", "last_reset", "max", "mean", "min", "state", "sum"}
    type_set &= allowed
    if not type_set:
        type_set = {"mean", "min", "max"}

    try:
        start_dt = parse_time(start, default_hours=24)
        end_dt = parse_time(end) if end else dt_util.now()
    except ValueError as err:
        return {"error": str(err)}

    try:
        from homeassistant.components.recorder import get_instance
        from homeassistant.components.recorder.statistics import statistics_during_period
    except ImportError:
        return {"error": "recorder integration is not available"}

    if "recorder" not in hass.config.components:
        return {"error": "recorder is not enabled in Home Assistant"}

    instance = get_instance(hass)
    start_utc = dt_util.as_utc(start_dt)
    end_utc = dt_util.as_utc(end_dt)

    def _fetch() -> dict:
        return statistics_during_period(
            hass,
            start_utc,
            end_utc,
            set(entity_ids),
            period,  # type: ignore[arg-type]
            None,
            type_set,  # type: ignore[arg-type]
        )

    try:
        raw = await instance.async_add_executor_job(_fetch)
    except Exception as err:  # noqa: BLE001
        _LOGGER.exception("Statistics fetch failed")
        return {"error": f"Statistics fetch failed: {err}"}

    # Serialize rows (may contain datetimes)
    stats: dict[str, list[dict[str, Any]]] = {}
    for sid, rows in (raw or {}).items():
        out_rows = []
        for row in rows:
            if hasattr(row, "_asdict"):
                item = dict(row._asdict())
            elif isinstance(row, dict):
                item = dict(row)
            else:
                item = {"value": str(row)}
            for key, val in list(item.items()):
                if hasattr(val, "isoformat"):
                    item[key] = val.isoformat()
            out_rows.append(item)
        stats[sid] = out_rows

    return {
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "period": period,
        "types": sorted(type_set),
        "statistics": stats,
    }
