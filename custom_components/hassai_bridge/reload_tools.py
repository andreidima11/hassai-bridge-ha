"""Selective Home Assistant reload tools."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)

# Logical target -> (domain, service)
RELOAD_TARGETS: dict[str, tuple[str, str]] = {
    "all": ("homeassistant", "reload_all"),
    "core": ("homeassistant", "reload_core_config"),
    "templates": ("homeassistant", "reload_custom_templates"),
    "automation": ("automation", "reload"),
    "script": ("script", "reload"),
    "scene": ("scene", "reload"),
    "template": ("template", "reload"),
    "input_boolean": ("input_boolean", "reload"),
    "input_button": ("input_button", "reload"),
    "input_datetime": ("input_datetime", "reload"),
    "input_number": ("input_number", "reload"),
    "input_select": ("input_select", "reload"),
    "input_text": ("input_text", "reload"),
    "group": ("group", "reload"),
    "person": ("person", "reload"),
    "zone": ("zone", "reload"),
    "timer": ("timer", "reload"),
    "counter": ("counter", "reload"),
    "schedule": ("schedule", "reload"),
}


async def reload_config(
    hass: HomeAssistant,
    *,
    target: str,
    confirm: bool = False,
) -> dict[str, Any]:
    """Reload a Home Assistant config domain/component."""
    target = (target or "").strip().lower()
    if target not in RELOAD_TARGETS:
        return {
            "error": f"Unknown reload target: {target}",
            "supported": sorted(RELOAD_TARGETS),
        }

    domain, service = RELOAD_TARGETS[target]
    preview = {
        "target": target,
        "service": f"{domain}.{service}",
    }
    if not confirm:
        return {
            "preview": preview,
            "message": "Call again with confirm=true to reload.",
            "supported": sorted(RELOAD_TARGETS),
        }

    if not hass.services.has_service(domain, service):
        return {
            "error": f"Service {domain}.{service} is not available on this HA instance",
            "preview": preview,
        }

    try:
        await hass.services.async_call(domain, service, {}, blocking=True)
    except HomeAssistantError as err:
        return {"error": str(err), "preview": preview}
    except Exception as err:  # noqa: BLE001
        _LOGGER.exception("Reload failed for %s", target)
        return {"error": f"Reload failed: {err}", "preview": preview}

    return {"ok": True, "reloaded": target, "service": f"{domain}.{service}"}
