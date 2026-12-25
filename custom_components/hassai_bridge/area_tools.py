"""Area registry tools."""
from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from .tool_utils import entity_summary


def list_areas(hass: HomeAssistant) -> dict[str, Any]:
    area_reg = ar.async_get(hass)
    areas = [
        {
            "area_id": area.id,
            "name": area.name,
            "aliases": list(area.aliases or []),
            "floor_id": getattr(area, "floor_id", None),
            "icon": getattr(area, "icon", None),
        }
        for area in area_reg.async_list_areas()
    ]
    areas.sort(key=lambda a: (a["name"] or "").lower())
    return {"count": len(areas), "areas": areas}


def _resolve_area_id(hass: HomeAssistant, area: str | None) -> str | None:
    if not area:
        return None
    area_reg = ar.async_get(hass)
    needle = area.strip().lower()
    # Direct id
    if area_reg.async_get_area(area):
        return area
    for item in area_reg.async_list_areas():
        if item.name.lower() == needle:
            return item.id
        if any(a.lower() == needle for a in (item.aliases or [])):
            return item.id
    # Partial match
    matches = [
        item
        for item in area_reg.async_list_areas()
        if needle in item.name.lower()
        or any(needle in a.lower() for a in (item.aliases or []))
    ]
    if len(matches) == 1:
        return matches[0].id
    return None


def get_area_entities(
    hass: HomeAssistant,
    *,
    area: str | None = None,
    domain: str | None = None,
    include_unavailable: bool = True,
) -> dict[str, Any]:
    """List entities belonging to an area (via entity or device area)."""
    if not area:
        return {"error": "area is required (name, alias, or area_id)"}

    area_id = _resolve_area_id(hass, area)
    if not area_id:
        return {"error": f"Area not found: {area}", "areas": list_areas(hass)["areas"]}

    area_reg = ar.async_get(hass)
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    area_entry = area_reg.async_get_area(area_id)

    device_ids = {
        device.id for device in dr.async_entries_for_area(dev_reg, area_id)
    }

    domain_filter = domain.strip().lower() if domain else None
    entities: list[dict[str, Any]] = []
    for entry in ent_reg.entities.values():
        if entry.disabled_by is not None:
            continue
        in_area = entry.area_id == area_id or (
            entry.device_id is not None and entry.device_id in device_ids
        )
        if not in_area:
            continue
        if domain_filter and entry.domain != domain_filter:
            continue
        state = hass.states.get(entry.entity_id)
        if state is None and not include_unavailable:
            continue
        summary = entity_summary(hass, entry.entity_id)
        summary["area_id"] = area_id
        entities.append(summary)

    entities.sort(key=lambda e: (e.get("domain") or "", e["entity_id"]))
    return {
        "area_id": area_id,
        "area_name": area_entry.name if area_entry else area_id,
        "count": len(entities),
        "entities": entities,
    }
