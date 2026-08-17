"""Lovelace dashboard / view / card Assist tools."""
from __future__ import annotations

import copy
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)

_MAX_CARD_PREVIEW = 40


def _lovelace_data(hass: HomeAssistant) -> Any | None:
    return hass.data.get("lovelace")


def _get_dashboard(hass: HomeAssistant, url_path: str | None):
    data = _lovelace_data(hass)
    if data is None:
        return None, {"error": "Lovelace is not available on this Home Assistant instance"}

    dashboards = getattr(data, "dashboards", None) or {}
    # Normalize empty string to default dashboard
    key: str | None
    if url_path in (None, "", "default", "lovelace", "home"):
        # Prefer explicit "lovelace" panel if present, else default None
        if "lovelace" in dashboards:
            key = "lovelace"
        elif None in dashboards:
            key = None
        elif url_path and url_path in dashboards:
            key = url_path
        else:
            return None, {
                "error": "Default dashboard not found",
                "available": _dashboard_keys(dashboards),
            }
    else:
        key = url_path
        if key not in dashboards:
            return None, {
                "error": f"Dashboard not found: {url_path}",
                "available": _dashboard_keys(dashboards),
            }
    return dashboards[key], None


def _dashboard_keys(dashboards: dict) -> list[str]:
    out = []
    for key in dashboards:
        out.append("default" if key is None else str(key))
    return sorted(out)


def _summarize_view(view: dict[str, Any], index: int) -> dict[str, Any]:
    cards = view.get("cards") or []
    sections = view.get("sections") or []
    return {
        "index": index,
        "title": view.get("title"),
        "path": view.get("path"),
        "icon": view.get("icon"),
        "type": view.get("type"),
        "card_count": len(cards) if isinstance(cards, list) else 0,
        "section_count": len(sections) if isinstance(sections, list) else 0,
    }


def _card_brief(card: dict[str, Any], index: int) -> dict[str, Any]:
    return {
        "index": index,
        "type": card.get("type"),
        "title": card.get("title") or card.get("name"),
        "entity": card.get("entity"),
        "entities_count": len(card.get("entities") or [])
        if isinstance(card.get("entities"), list)
        else None,
    }


async def list_dashboards(hass: HomeAssistant) -> dict[str, Any]:
    """List Lovelace dashboards."""
    data = _lovelace_data(hass)
    if data is None:
        return {"error": "Lovelace is not available"}

    dashboards = getattr(data, "dashboards", {}) or {}
    items: list[dict[str, Any]] = []
    for key, dash in dashboards.items():
        meta = getattr(dash, "config", None) or {}
        try:
            info = await dash.async_get_info()
        except Exception:  # noqa: BLE001
            info = {"mode": getattr(dash, "mode", "unknown")}
        mode = info.get("mode") or getattr(dash, "mode", "unknown")
        items.append(
            {
                "url_path": "default" if key is None else key,
                "title": meta.get("title") or ("Overview" if key is None else key),
                "icon": meta.get("icon"),
                "mode": mode,
                "editable": mode == "storage",
                "require_admin": meta.get("require_admin"),
                "show_in_sidebar": meta.get("show_in_sidebar"),
                "views": info.get("views"),
            }
        )
    items.sort(key=lambda i: (i["url_path"] != "default", i["url_path"] or ""))
    return {"count": len(items), "dashboards": items}


async def get_dashboard(
    hass: HomeAssistant,
    *,
    url_path: str | None = None,
    include_cards: bool = False,
) -> dict[str, Any]:
    """Get dashboard config / view summary."""
    dash, err = _get_dashboard(hass, url_path)
    if err:
        return err

    mode = getattr(dash, "mode", "unknown")
    try:
        config = await dash.async_load(False)
    except Exception as exc:  # noqa: BLE001
        return {
            "error": f"Failed to load dashboard: {exc}",
            "url_path": url_path or "default",
            "mode": mode,
            "hint": "Auto-generated Overview has no saved config until you take control in the UI.",
        }

    views = config.get("views") or []
    summary = [_summarize_view(v, i) for i, v in enumerate(views) if isinstance(v, dict)]
    result: dict[str, Any] = {
        "url_path": url_path or "default",
        "mode": mode,
        "editable": mode == "storage",
        "title": config.get("title"),
        "view_count": len(summary),
        "views": summary,
    }
    if include_cards:
        # Keep payload bounded for LLM context
        detailed = []
        for i, view in enumerate(views):
            if not isinstance(view, dict):
                continue
            cards = view.get("cards") or []
            brief_cards = [
                _card_brief(c, ci)
                for ci, c in enumerate(cards)
                if isinstance(c, dict)
            ][:_MAX_CARD_PREVIEW]
            detailed.append({**_summarize_view(view, i), "cards": brief_cards})
        result["views_detailed"] = detailed
    return result


async def get_dashboard_view(
    hass: HomeAssistant,
    *,
    url_path: str | None = None,
    view_index: int | None = None,
    view_path: str | None = None,
    view_title: str | None = None,
    include_full_cards: bool = True,
) -> dict[str, Any]:
    """Get one dashboard view (page) by index/path/title."""
    dash, err = _get_dashboard(hass, url_path)
    if err:
        return err
    try:
        config = await dash.async_load(False)
    except Exception as exc:  # noqa: BLE001
        return {"error": f"Failed to load dashboard: {exc}"}

    views = config.get("views") or []
    idx = _resolve_view_index(views, view_index, view_path, view_title)
    if idx is None:
        return {
            "error": "View not found",
            "views": [_summarize_view(v, i) for i, v in enumerate(views) if isinstance(v, dict)],
        }

    view = copy.deepcopy(views[idx])
    cards = view.get("cards") or []
    result: dict[str, Any] = {
        "url_path": url_path or "default",
        "mode": getattr(dash, "mode", "unknown"),
        "editable": getattr(dash, "mode", None) == "storage",
        "view_index": idx,
        "view": {
            "title": view.get("title"),
            "path": view.get("path"),
            "icon": view.get("icon"),
            "type": view.get("type"),
            "badges": view.get("badges"),
            "cards": cards if include_full_cards else [
                _card_brief(c, i) for i, c in enumerate(cards) if isinstance(c, dict)
            ],
            "sections": view.get("sections") if include_full_cards else None,
        },
    }
    return result


def _resolve_view_index(
    views: list,
    view_index: int | None,
    view_path: str | None,
    view_title: str | None,
) -> int | None:
    if view_index is not None:
        try:
            idx = int(view_index)
        except (TypeError, ValueError):
            return None
        if 0 <= idx < len(views):
            return idx
        return None
    if view_path:
        needle = view_path.strip().lower()
        for i, view in enumerate(views):
            if isinstance(view, dict) and str(view.get("path") or "").lower() == needle:
                return i
    if view_title:
        needle = view_title.strip().lower()
        matches = [
            i
            for i, view in enumerate(views)
            if isinstance(view, dict) and str(view.get("title") or "").lower() == needle
        ]
        if len(matches) == 1:
            return matches[0]
        # partial
        partial = [
            i
            for i, view in enumerate(views)
            if isinstance(view, dict) and needle in str(view.get("title") or "").lower()
        ]
        if len(partial) == 1:
            return partial[0]
    return None


async def update_dashboard(
    hass: HomeAssistant,
    *,
    url_path: str | None = None,
    config: dict[str, Any] | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    """Replace an entire storage-mode dashboard config."""
    if not isinstance(config, dict) or "views" not in config:
        return {"error": "config object with a 'views' list is required"}

    dash, err = _get_dashboard(hass, url_path)
    if err:
        return err
    mode = getattr(dash, "mode", "unknown")
    if mode != "storage":
        return {
            "error": f"Dashboard mode '{mode}' is read-only from Assist. Only storage-mode dashboards can be edited.",
            "url_path": url_path or "default",
        }

    preview = {
        "url_path": url_path or "default",
        "view_count": len(config.get("views") or []),
        "title": config.get("title"),
    }
    if not confirm:
        return {
            "preview": preview,
            "message": "Call again with confirm=true to save the full dashboard config.",
        }

    try:
        await dash.async_save(config)
    except HomeAssistantError as exc:
        return {"error": str(exc), "preview": preview}
    except Exception as exc:  # noqa: BLE001
        _LOGGER.exception("Dashboard save failed")
        return {"error": f"Save failed: {exc}", "preview": preview}

    return {"ok": True, "saved": preview}


async def update_dashboard_view(
    hass: HomeAssistant,
    *,
    url_path: str | None = None,
    action: str = "update",
    view_index: int | None = None,
    view_path: str | None = None,
    view_title: str | None = None,
    view: dict[str, Any] | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    """Add, update, or delete a dashboard view/page."""
    action = (action or "update").strip().lower()
    if action not in {"add", "update", "delete"}:
        return {"error": "action must be add, update, or delete"}

    dash, err = _get_dashboard(hass, url_path)
    if err:
        return err
    if getattr(dash, "mode", None) != "storage":
        return {
            "error": "Only storage-mode dashboards can be edited from Assist",
            "mode": getattr(dash, "mode", None),
        }

    try:
        config = copy.deepcopy(await dash.async_load(False))
    except Exception as exc:  # noqa: BLE001
        return {"error": f"Failed to load dashboard: {exc}"}

    views = list(config.get("views") or [])
    preview: dict[str, Any] = {
        "url_path": url_path or "default",
        "action": action,
    }

    if action == "add":
        if not isinstance(view, dict):
            return {"error": "view object is required for add"}
        preview["new_view"] = {
            "title": view.get("title"),
            "path": view.get("path"),
            "card_count": len(view.get("cards") or []),
        }
        if not confirm:
            return {
                "preview": preview,
                "message": "Call again with confirm=true to add the view.",
            }
        views.append(view)
    else:
        idx = _resolve_view_index(views, view_index, view_path, view_title)
        if idx is None:
            return {
                "error": "View not found",
                "views": [_summarize_view(v, i) for i, v in enumerate(views) if isinstance(v, dict)],
            }
        preview["view_index"] = idx
        preview["existing"] = _summarize_view(views[idx], idx)
        if action == "delete":
            if not confirm:
                return {
                    "preview": preview,
                    "message": "Call again with confirm=true to delete the view.",
                }
            views.pop(idx)
        else:
            if not isinstance(view, dict):
                return {"error": "view object is required for update"}
            preview["new_view"] = {
                "title": view.get("title"),
                "path": view.get("path"),
                "card_count": len(view.get("cards") or []),
            }
            if not confirm:
                return {
                    "preview": preview,
                    "message": "Call again with confirm=true to update the view.",
                }
            views[idx] = view

    config["views"] = views
    try:
        await dash.async_save(config)
    except HomeAssistantError as exc:
        return {"error": str(exc), "preview": preview}
    except Exception as exc:  # noqa: BLE001
        _LOGGER.exception("Dashboard view update failed")
        return {"error": f"Save failed: {exc}", "preview": preview}

    return {"ok": True, "result": preview, "view_count": len(views)}


async def update_dashboard_card(
    hass: HomeAssistant,
    *,
    url_path: str | None = None,
    action: str = "add",
    view_index: int | None = None,
    view_path: str | None = None,
    view_title: str | None = None,
    card_index: int | None = None,
    card: dict[str, Any] | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    """Add, update, or delete a card inside a dashboard view."""
    action = (action or "add").strip().lower()
    if action not in {"add", "update", "delete"}:
        return {"error": "action must be add, update, or delete"}

    dash, err = _get_dashboard(hass, url_path)
    if err:
        return err
    if getattr(dash, "mode", None) != "storage":
        return {
            "error": "Only storage-mode dashboards can be edited from Assist",
            "mode": getattr(dash, "mode", None),
        }

    try:
        config = copy.deepcopy(await dash.async_load(False))
    except Exception as exc:  # noqa: BLE001
        return {"error": f"Failed to load dashboard: {exc}"}

    views = list(config.get("views") or [])
    idx = _resolve_view_index(views, view_index, view_path, view_title)
    if idx is None:
        return {
            "error": "View not found",
            "views": [_summarize_view(v, i) for i, v in enumerate(views) if isinstance(v, dict)],
        }

    view = copy.deepcopy(views[idx])
    cards = list(view.get("cards") or [])
    preview: dict[str, Any] = {
        "url_path": url_path or "default",
        "action": action,
        "view_index": idx,
        "view_title": view.get("title"),
    }

    if action == "add":
        if not isinstance(card, dict) or not card.get("type"):
            return {"error": "card object with 'type' is required for add"}
        preview["card"] = _card_brief(card, len(cards))
        if not confirm:
            return {
                "preview": preview,
                "message": "Call again with confirm=true to add the card.",
            }
        cards.append(card)
    else:
        if card_index is None:
            return {"error": "card_index is required for update/delete"}
        try:
            cidx = int(card_index)
        except (TypeError, ValueError):
            return {"error": "card_index must be an integer"}
        if cidx < 0 or cidx >= len(cards):
            return {
                "error": f"card_index out of range (0..{max(0, len(cards)-1)})",
                "cards": [_card_brief(c, i) for i, c in enumerate(cards) if isinstance(c, dict)],
            }
        preview["card_index"] = cidx
        if isinstance(cards[cidx], dict):
            preview["existing"] = _card_brief(cards[cidx], cidx)
        if action == "delete":
            if not confirm:
                return {
                    "preview": preview,
                    "message": "Call again with confirm=true to delete the card.",
                }
            cards.pop(cidx)
        else:
            if not isinstance(card, dict) or not card.get("type"):
                return {"error": "card object with 'type' is required for update"}
            preview["card"] = _card_brief(card, cidx)
            if not confirm:
                return {
                    "preview": preview,
                    "message": "Call again with confirm=true to update the card.",
                }
            cards[cidx] = card

    view["cards"] = cards
    views[idx] = view
    config["views"] = views
    try:
        await dash.async_save(config)
    except HomeAssistantError as exc:
        return {"error": str(exc), "preview": preview}
    except Exception as exc:  # noqa: BLE001
        _LOGGER.exception("Dashboard card update failed")
        return {"error": f"Save failed: {exc}", "preview": preview}

    return {"ok": True, "result": preview, "card_count": len(cards)}
