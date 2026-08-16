"""Scenes, scripts, and input_* helper tools."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, split_entity_id
from homeassistant.exceptions import HomeAssistantError

from .tool_utils import entity_summary, list_states_by_domains

_LOGGER = logging.getLogger(__name__)

HELPER_DOMAINS = {
    "input_boolean",
    "input_button",
    "input_datetime",
    "input_number",
    "input_select",
    "input_text",
}


def list_scenes(hass: HomeAssistant) -> dict[str, Any]:
    scenes = list_states_by_domains(hass, {"scene"})
    return {"count": len(scenes), "scenes": scenes}


def list_scripts(hass: HomeAssistant) -> dict[str, Any]:
    scripts = list_states_by_domains(hass, {"script"})
    return {"count": len(scripts), "scripts": scripts}


def list_helpers(
    hass: HomeAssistant, *, domain: str | None = None
) -> dict[str, Any]:
    domains = HELPER_DOMAINS
    if domain:
        domain = domain.strip().lower()
        if domain not in HELPER_DOMAINS:
            return {
                "error": f"Unsupported helper domain: {domain}",
                "supported": sorted(HELPER_DOMAINS),
            }
        domains = {domain}
    helpers = list_states_by_domains(hass, domains)
    return {"count": len(helpers), "helpers": helpers}


async def activate_scene(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    entity_id = (entity_id or "").strip()
    if not entity_id.startswith("scene."):
        return {"error": "entity_id must be a scene.* id"}
    if hass.states.get(entity_id) is None:
        return {"error": f"Scene not found: {entity_id}"}
    try:
        await hass.services.async_call(
            "scene", "turn_on", {"entity_id": entity_id}, blocking=True
        )
    except HomeAssistantError as err:
        return {"error": str(err)}
    return {"ok": True, "activated": entity_id}


async def run_script(
    hass: HomeAssistant,
    entity_id: str | None = None,
    script_id: str | None = None,
    variables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if entity_id:
        entity_id = entity_id.strip()
    elif script_id:
        script_id = script_id.strip()
        entity_id = script_id if script_id.startswith("script.") else f"script.{script_id}"
    else:
        return {"error": "entity_id or script_id is required"}

    if not entity_id.startswith("script."):
        return {"error": "entity_id must be a script.* id"}
    if hass.states.get(entity_id) is None:
        return {"error": f"Script not found: {entity_id}"}

    service = split_entity_id(entity_id)[1]
    data = dict(variables or {})
    try:
        # Prefer script.<id> service when available; fall back to script.turn_on
        if hass.services.has_service("script", service):
            await hass.services.async_call("script", service, data, blocking=True)
        else:
            data["entity_id"] = entity_id
            await hass.services.async_call("script", "turn_on", data, blocking=True)
    except HomeAssistantError as err:
        return {"error": str(err)}
    return {"ok": True, "ran": entity_id, "variables": variables or {}}


async def set_helper(
    hass: HomeAssistant,
    entity_id: str,
    value: Any = None,
    *,
    confirm: bool = False,
) -> dict[str, Any]:
    """Set an input_* helper value."""
    entity_id = (entity_id or "").strip()
    domain = split_entity_id(entity_id)[0] if "." in entity_id else ""
    if domain not in HELPER_DOMAINS:
        return {
            "error": f"entity_id must be one of: {', '.join(sorted(HELPER_DOMAINS))}",
        }
    state = hass.states.get(entity_id)
    if state is None:
        return {"error": f"Helper not found: {entity_id}"}

    preview = {
        "entity_id": entity_id,
        "domain": domain,
        "current": state.state,
        "new_value": value,
    }
    if not confirm:
        return {
            "preview": preview,
            "message": "Call again with confirm=true to apply.",
        }

    try:
        if domain == "input_boolean":
            if value is True or str(value).lower() in {"on", "true", "1"}:
                await hass.services.async_call(
                    domain, "turn_on", {"entity_id": entity_id}, blocking=True
                )
            elif value is False or str(value).lower() in {"off", "false", "0"}:
                await hass.services.async_call(
                    domain, "turn_off", {"entity_id": entity_id}, blocking=True
                )
            else:
                await hass.services.async_call(
                    domain, "toggle", {"entity_id": entity_id}, blocking=True
                )
        elif domain == "input_button":
            await hass.services.async_call(
                domain, "press", {"entity_id": entity_id}, blocking=True
            )
        elif domain == "input_number":
            await hass.services.async_call(
                domain,
                "set_value",
                {"entity_id": entity_id, "value": float(value)},
                blocking=True,
            )
        elif domain == "input_text":
            await hass.services.async_call(
                domain,
                "set_value",
                {"entity_id": entity_id, "value": str(value)},
                blocking=True,
            )
        elif domain == "input_select":
            await hass.services.async_call(
                domain,
                "select_option",
                {"entity_id": entity_id, "option": str(value)},
                blocking=True,
            )
        elif domain == "input_datetime":
            data: dict[str, Any] = {"entity_id": entity_id}
            if isinstance(value, dict):
                data.update(value)
            else:
                data["datetime"] = str(value)
            await hass.services.async_call(domain, "set_datetime", data, blocking=True)
        else:
            return {"error": f"Unsupported helper domain: {domain}"}
    except (HomeAssistantError, TypeError, ValueError) as err:
        return {"error": str(err)}

    new_state = hass.states.get(entity_id)
    return {
        "ok": True,
        "entity_id": entity_id,
        "old": state.state,
        "new": new_state.state if new_state else None,
    }
