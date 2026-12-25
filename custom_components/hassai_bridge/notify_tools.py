"""Notify, TTS, and calendar Assist tools."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant, split_entity_id
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .tool_utils import list_states_by_domains, parse_time

_LOGGER = logging.getLogger(__name__)


def list_notify_services(hass: HomeAssistant) -> dict[str, Any]:
    """List available notify.* services and notify entities."""
    services = sorted(hass.services.async_services().get("notify", {}).keys())
    entities = list_states_by_domains(hass, {"notify"})
    return {
        "services": [f"notify.{name}" for name in services],
        "entities": entities,
        "count": len(services) + len(entities),
    }


def list_calendars(hass: HomeAssistant) -> dict[str, Any]:
    calendars = list_states_by_domains(hass, {"calendar"})
    return {"count": len(calendars), "calendars": calendars}


def list_tts_engines(hass: HomeAssistant) -> dict[str, Any]:
    """List TTS entity engines and media_player targets."""
    tts_entities = list_states_by_domains(hass, {"tts"})
    media_players = list_states_by_domains(hass, {"media_player"})
    legacy = sorted(hass.services.async_services().get("tts", {}).keys())
    return {
        "tts_entities": tts_entities,
        "tts_services": [f"tts.{name}" for name in legacy],
        "media_players": media_players,
    }


async def send_notification(
    hass: HomeAssistant,
    *,
    message: str,
    title: str | None = None,
    target: str | None = None,
    data: dict[str, Any] | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    """Send a notification via notify service/entity or persistent_notification."""
    message = (message or "").strip()
    if not message:
        return {"error": "message is required"}

    target = (target or "persistent_notification").strip()
    preview = {
        "target": target,
        "title": title,
        "message": message,
        "data": data or {},
    }
    if not confirm:
        return {
            "preview": preview,
            "message": "Call again with confirm=true to send the notification.",
        }

    try:
        if target in {"persistent_notification", "notify.persistent_notification"}:
            service_data: dict[str, Any] = {"message": message}
            if title:
                service_data["title"] = title
            if data:
                service_data.update(data)
            await hass.services.async_call(
                "persistent_notification",
                "create",
                service_data,
                blocking=True,
            )
            return {"ok": True, "sent_via": "persistent_notification.create", **preview}

        # notify entity (HA 2024+): notify.send_message
        if target.startswith("notify.") and hass.states.get(target) is not None:
            service_data = {"entity_id": target, "message": message}
            if title:
                service_data["title"] = title
            if data:
                service_data["data"] = data
            if hass.services.has_service("notify", "send_message"):
                await hass.services.async_call(
                    "notify", "send_message", service_data, blocking=True
                )
                return {"ok": True, "sent_via": "notify.send_message", **preview}

        # Legacy notify.<service>
        domain, service = split_entity_id(target) if "." in target else ("notify", target)
        if domain != "notify":
            return {"error": f"Unsupported notify target: {target}"}
        if not hass.services.has_service("notify", service):
            return {
                "error": f"Notify service not found: notify.{service}",
                "available": list_notify_services(hass),
            }
        service_data = {"message": message}
        if title:
            service_data["title"] = title
        if data:
            service_data["data"] = data
        await hass.services.async_call("notify", service, service_data, blocking=True)
        return {"ok": True, "sent_via": f"notify.{service}", **preview}
    except HomeAssistantError as err:
        return {"error": str(err), "preview": preview}


async def speak_tts(
    hass: HomeAssistant,
    *,
    message: str,
    entity_id: str | None = None,
    media_player_entity_id: str | None = None,
    cache: bool = True,
    confirm: bool = False,
) -> dict[str, Any]:
    """Speak a message via TTS to a media player."""
    message = (message or "").strip()
    if not message:
        return {"error": "message is required"}

    media_player = (media_player_entity_id or "").strip()
    if not media_player:
        return {"error": "media_player_entity_id is required (e.g. media_player.living_room)"}
    if not media_player.startswith("media_player."):
        return {"error": "media_player_entity_id must be a media_player.* id"}
    if hass.states.get(media_player) is None:
        return {"error": f"Media player not found: {media_player}"}

    tts_entity = (entity_id or "").strip() or None
    preview = {
        "message": message,
        "tts_entity_id": tts_entity,
        "media_player_entity_id": media_player,
        "cache": cache,
    }
    if not confirm:
        return {
            "preview": preview,
            "message": "Call again with confirm=true to speak.",
        }

    try:
        if tts_entity and hass.services.has_service("tts", "speak"):
            data = {
                "entity_id": tts_entity,
                "media_player_entity_id": media_player,
                "message": message,
                "cache": cache,
            }
            await hass.services.async_call("tts", "speak", data, blocking=True)
            return {"ok": True, "spoken_via": "tts.speak", **preview}

        # Legacy fallback: tts.google_translate_say / configured default
        legacy_services = hass.services.async_services().get("tts", {})
        for candidate in ("cloud_say", "google_translate_say", "speak"):
            if candidate in legacy_services and candidate != "speak":
                data = {"entity_id": media_player, "message": message, "cache": cache}
                await hass.services.async_call("tts", candidate, data, blocking=True)
                return {"ok": True, "spoken_via": f"tts.{candidate}", **preview}

        if "speak" in legacy_services and tts_entity:
            data = {
                "entity_id": tts_entity,
                "media_player_entity_id": media_player,
                "message": message,
                "cache": cache,
            }
            await hass.services.async_call("tts", "speak", data, blocking=True)
            return {"ok": True, "spoken_via": "tts.speak", **preview}

        return {
            "error": "No usable TTS service found. Configure a TTS entity and pass entity_id.",
            "available": list_tts_engines(hass),
            "preview": preview,
        }
    except HomeAssistantError as err:
        return {"error": str(err), "preview": preview}


async def get_calendar_events(
    hass: HomeAssistant,
    *,
    entity_id: str | None = None,
    start: str | None = None,
    end: str | None = None,
    duration_hours: int | None = None,
) -> dict[str, Any]:
    """Get calendar events for one or all calendars."""
    try:
        start_dt = parse_time(start) if start else dt_util.now()
        if end:
            end_dt = parse_time(end)
        else:
            hours = int(duration_hours or 24)
            hours = max(1, min(hours, 24 * 62))
            end_dt = start_dt + timedelta(hours=hours)
    except ValueError as err:
        return {"error": str(err)}

    if start_dt >= end_dt:
        return {"error": "start must be before end"}

    calendars: list[str]
    if entity_id:
        entity_id = entity_id.strip()
        if not entity_id.startswith("calendar."):
            return {"error": "entity_id must be a calendar.* id"}
        if hass.states.get(entity_id) is None:
            return {"error": f"Calendar not found: {entity_id}"}
        calendars = [entity_id]
    else:
        calendars = [s.entity_id for s in hass.states.async_all("calendar")]
        if not calendars:
            return {"error": "No calendar entities found"}

    if not hass.services.has_service("calendar", "get_events"):
        return {"error": "calendar.get_events service is not available"}

    all_events: list[dict[str, Any]] = []
    errors: list[str] = []
    for cal_id in calendars[:20]:
        try:
            response = await hass.services.async_call(
                "calendar",
                "get_events",
                {
                    "entity_id": cal_id,
                    "start_date_time": start_dt.isoformat(),
                    "end_date_time": end_dt.isoformat(),
                },
                blocking=True,
                return_response=True,
            )
        except HomeAssistantError as err:
            errors.append(f"{cal_id}: {err}")
            continue
        except TypeError:
            # Older HA without return_response
            errors.append(f"{cal_id}: calendar.get_events response unsupported on this HA version")
            continue

        # Response shape: {entity_id: {"events": [...]}} or {"events": [...]}
        if isinstance(response, dict):
            if cal_id in response and isinstance(response[cal_id], dict):
                events = response[cal_id].get("events") or []
            else:
                events = response.get("events") or []
            for event in events:
                if isinstance(event, dict):
                    item = dict(event)
                    item["calendar"] = cal_id
                    all_events.append(item)

    # Sort by start if present
    def _start_key(ev: dict[str, Any]) -> str:
        return str(ev.get("start") or ev.get("dtstart") or "")

    all_events.sort(key=_start_key)
    result: dict[str, Any] = {
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "calendars": calendars,
        "count": len(all_events),
        "events": all_events[:100],
    }
    if errors:
        result["errors"] = errors
    return result
