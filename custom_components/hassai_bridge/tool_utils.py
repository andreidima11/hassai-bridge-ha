"""Shared helpers for Assist native tools."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from homeassistant.core import HomeAssistant, split_entity_id
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.util import dt as dt_util

_RELATIVE_RE = re.compile(
    r"^\s*(?:last\s+)?(\d+)\s*(m|min|mins|minute|minutes|h|hr|hour|hours|d|day|days|w|week|weeks)\s*$",
    re.IGNORECASE,
)


def parse_time(value: str | datetime | None, *, default_hours: int | None = None) -> datetime:
    """Parse ISO/relative time into timezone-aware datetime (local HA time as aware)."""
    now = dt_util.now()
    if value is None or value == "":
        if default_hours is None:
            return now
        return now - timedelta(hours=default_hours)
    if isinstance(value, datetime):
        return dt_util.as_local(value) if value.tzinfo else dt_util.as_local(
            value.replace(tzinfo=timezone.utc)
        )

    text = str(value).strip()
    match = _RELATIVE_RE.match(text)
    if match:
        amount = int(match.group(1))
        unit = match.group(2).lower()
        if unit.startswith("m"):
            delta = timedelta(minutes=amount)
        elif unit.startswith("h"):
            delta = timedelta(hours=amount)
        elif unit.startswith("d"):
            delta = timedelta(days=amount)
        else:
            delta = timedelta(weeks=amount)
        return now - delta

    parsed = dt_util.parse_datetime(text)
    if parsed is None:
        raise ValueError(f"Invalid time: {value}")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
    return dt_util.as_local(parsed)


def entity_summary(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    """Compact entity summary."""
    state = hass.states.get(entity_id)
    ent_reg = er.async_get(hass)
    entry = ent_reg.async_get(entity_id)
    area_name = None
    if entry and entry.area_id:
        area = ar.async_get(hass).async_get_area(entry.area_id)
        area_name = area.name if area else entry.area_id
    domain = split_entity_id(entity_id)[0]
    return {
        "entity_id": entity_id,
        "domain": domain,
        "name": state.name if state else (entry.name if entry else entity_id),
        "state": state.state if state else None,
        "area": area_name,
        "unit": (state.attributes.get("unit_of_measurement") if state else None),
        "device_class": (state.attributes.get("device_class") if state else None),
        "friendly_name": (state.attributes.get("friendly_name") if state else None),
    }


def list_states_by_domains(hass: HomeAssistant, domains: set[str]) -> list[dict[str, Any]]:
    """List live states for domains."""
    results = []
    for state in hass.states.async_all():
        domain = split_entity_id(state.entity_id)[0]
        if domain in domains:
            results.append(entity_summary(hass, state.entity_id))
    results.sort(key=lambda item: (item.get("area") or "", item["entity_id"]))
    return results
