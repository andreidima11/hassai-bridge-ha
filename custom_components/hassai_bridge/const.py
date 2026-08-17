"""Constants for the HASSAI Bridge integration."""

DOMAIN = "hassai_bridge"
DEFAULT_NAME = "HASSAI Bridge"

CONF_BASE_URL = "base_url"
CONF_API_KEY = "api_key"

CONF_PROMPT = "prompt"
CONF_CHAT_MODEL = "chat_model"
CONF_MAX_TOKENS = "max_tokens"
CONF_TEMPERATURE = "temperature"
CONF_MAX_FUNCTION_CALLS_PER_CONVERSATION = "max_function_calls_per_conversation"
CONF_FUNCTIONS = "functions"

DEFAULT_CHAT_MODEL = "default"
DEFAULT_MAX_TOKENS = 2048
DEFAULT_TEMPERATURE = 0.7
DEFAULT_MAX_FUNCTION_CALLS_PER_CONVERSATION = 8
DEFAULT_CONTEXT_THRESHOLD = 12000

DEFAULT_PROMPT = """Current Time: {{now()}}

Available Devices:
```csv
entity_id,name,state,area,aliases
{% for entity in exposed_entities -%}
{{ entity.entity_id }},{{ entity.name }},{{ entity.state }},{{ entity.area }},{{entity.aliases | join('/')}}
{% endfor -%}
```

The current state of devices is provided in available devices.
Use execute_services only for requested device actions, not for reading current states.
Do not execute services without the user's confirmation.
Do not restate or appreciate what the user says; make a quick inquiry when needed.

Automation rules:
- You can list, inspect, create, update, delete, and enable/disable Home Assistant automations.
- For create/update/delete you MUST first explain the plan, ask for explicit confirmation, then call the tool again with confirm=true.
- Prefer modern keys: triggers, conditions, actions.
- Keep automations simple and safe; never target unexposed entities in actions.

Diagnostics:
- Use get_ha_logs for Home Assistant WARNING/ERROR diagnostics from chat.
- Use get_bridge_logs for HASSAI Bridge server logs.
- Prefer filtering with search/level; summarize findings instead of dumping raw walls of text.

History & statistics:
- Use get_history for recent state changes (relative times like "24h", "7d" are allowed).
- Use get_statistics for averages/min/max/sum over hour/day/week periods.
- Do NOT invent past values — always query tools.

Scenes, scripts, helpers:
- list_scenes / activate_scene, list_scripts / run_script, list_helpers / set_helper.
- set_helper requires confirm=true after explaining the change.

Areas:
- list_areas, then get_area_entities for "everything in <room>" style questions.

Automation traces:
- list_traces then get_trace to explain why an automation ran or did not run.

Reload:
- reload_config can reload automation/script/scene/template/helpers/core/all.
- Always preview first; only apply with confirm=true.

Notifications & calendar:
- list_notify_services / send_notification for phone/HA notifications (confirm=true to send).
- list_calendars / get_calendar_events for schedule questions ("what's tomorrow?").
- list_tts_engines / speak_tts to announce on a media_player (confirm=true).

Dashboards (Lovelace):
- list_dashboards / get_dashboard / get_dashboard_view to inspect UI pages.
- update_dashboard_view / update_dashboard_card / update_dashboard to modify storage-mode dashboards.
- YAML-mode dashboards are read-only. Always preview first; apply only with confirm=true.
- Prefer small card/view edits over rewriting an entire dashboard.
- After dashboard tools, always reply with a short confirmation of what you inspected or changed. Never end with an empty message.
"""

DEFAULT_CONF_FUNCTIONS = [
    {
        "spec": {
            "name": "execute_services",
            "description": "Use this function to execute service of devices in Home Assistant.",
            "parameters": {
                "type": "object",
                "properties": {
                    "list": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "domain": {
                                    "type": "string",
                                    "description": "The domain of the service",
                                },
                                "service": {
                                    "type": "string",
                                    "description": "The service to be called",
                                },
                                "service_data": {
                                    "type": "object",
                                    "description": "The service data object to indicate what to control.",
                                    "properties": {
                                        "entity_id": {
                                            "type": "string",
                                            "description": "The entity_id retrieved from available devices. It must start with domain, followed by dot character.",
                                        }
                                    },
                                    "required": ["entity_id"],
                                },
                            },
                            "required": ["domain", "service", "service_data"],
                        },
                    }
                },
            },
        },
        "function": {"type": "native", "name": "execute_service"},
    },
    {
        "spec": {
            "name": "list_automations",
            "description": "List Home Assistant automations with id, alias, entity_id, and enabled state.",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "list_automations"},
    },
    {
        "spec": {
            "name": "get_automation",
            "description": "Get one automation's live state and YAML config (if editable).",
            "parameters": {
                "type": "object",
                "properties": {
                    "automation_id": {
                        "type": "string",
                        "description": "Automation config id (unique id).",
                    },
                    "entity_id": {
                        "type": "string",
                        "description": "Automation entity_id, e.g. automation.lights_evening.",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "get_automation"},
    },
    {
        "spec": {
            "name": "create_automation",
            "description": (
                "Create a YAML automation in automations.yaml. "
                "First call with confirm=false to preview; after user approval call again with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "alias": {"type": "string", "description": "Friendly name"},
                    "description": {"type": "string"},
                    "triggers": {
                        "description": "Trigger config (object or list). Prefer modern 'triggers' schema.",
                    },
                    "conditions": {
                        "description": "Optional conditions (object or list).",
                    },
                    "actions": {
                        "description": "Action config (object or list).",
                    },
                    "mode": {
                        "type": "string",
                        "description": "single | restart | queued | parallel",
                    },
                    "automation_id": {
                        "type": "string",
                        "description": "Optional custom id; generated if omitted.",
                    },
                    "confirm": {
                        "type": "boolean",
                        "description": "Must be true to actually create after user confirmation.",
                    },
                },
                "required": ["alias", "triggers", "actions"],
            },
        },
        "function": {"type": "native", "name": "create_automation"},
    },
    {
        "spec": {
            "name": "update_automation",
            "description": (
                "Update an existing YAML automation. "
                "First call with confirm=false to preview; after user approval call again with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "automation_id": {
                        "type": "string",
                        "description": "Automation config id to update",
                    },
                    "updates": {
                        "type": "object",
                        "description": "Fields to merge (alias, triggers, conditions, actions, mode, description, ...)",
                    },
                    "confirm": {
                        "type": "boolean",
                        "description": "Must be true to actually update after user confirmation.",
                    },
                },
                "required": ["automation_id", "updates"],
            },
        },
        "function": {"type": "native", "name": "update_automation"},
    },
    {
        "spec": {
            "name": "delete_automation",
            "description": (
                "Delete a YAML automation. "
                "First call with confirm=false to preview; after user approval call again with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "automation_id": {"type": "string"},
                    "confirm": {
                        "type": "boolean",
                        "description": "Must be true to actually delete after user confirmation.",
                    },
                },
                "required": ["automation_id"],
            },
        },
        "function": {"type": "native", "name": "delete_automation"},
    },
    {
        "spec": {
            "name": "toggle_automation",
            "description": "Enable or disable an automation without editing YAML.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_id": {"type": "string"},
                    "automation_id": {"type": "string"},
                    "enabled": {
                        "type": "boolean",
                        "description": "true=enable, false=disable; omit to flip current state",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "toggle_automation"},
    },
    {
        "spec": {
            "name": "get_ha_logs",
            "description": (
                "Read recent Home Assistant system logs (WARNING/ERROR) for diagnostics. "
                "Use when the user asks why something failed, what errors occurred, or to troubleshoot."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "level": {
                        "type": "string",
                        "description": "Optional filter: ERROR, WARNING, or ALL (default ALL).",
                    },
                    "search": {
                        "type": "string",
                        "description": "Optional case-insensitive text filter (integration name, entity, error text).",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max entries to return (1-100, default 30).",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "get_ha_logs"},
    },
    {
        "spec": {
            "name": "get_bridge_logs",
            "description": (
                "Read recent HASSAI Bridge server logs for diagnostics "
                "(chat/API/memory/provider issues)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "level": {
                        "type": "string",
                        "description": "Optional filter: DEBUG, INFO, WARNING, ERROR, CRITICAL, or ALL.",
                    },
                    "search": {
                        "type": "string",
                        "description": "Optional case-insensitive text filter.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max entries to return (1-200, default 50).",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "get_bridge_logs"},
    },
    {
        "spec": {
            "name": "get_history",
            "description": (
                "Get Home Assistant state history for entities over a time range. "
                "Use for questions like when something changed, how often a door opened, etc."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "One or more entity_id values (max 10).",
                    },
                    "entity_id": {
                        "type": "string",
                        "description": "Single entity_id alternative to entity_ids.",
                    },
                    "start": {
                        "type": "string",
                        "description": "Start time ISO or relative like 24h, 7d (default 24h ago).",
                    },
                    "end": {
                        "type": "string",
                        "description": "End time ISO or relative (default now).",
                    },
                    "limit_per_entity": {
                        "type": "integer",
                        "description": "Max points per entity (default 50, max 200).",
                    },
                },
                "required": [],
            },
        },
        "function": {"type": "native", "name": "get_history"},
    },
    {
        "spec": {
            "name": "get_statistics",
            "description": (
                "Get long-term statistics (mean/min/max/sum/change) for sensors. "
                "Use for averages, energy totals, daily/weekly summaries."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Statistic/entity ids (max 10).",
                    },
                    "entity_id": {"type": "string"},
                    "start": {
                        "type": "string",
                        "description": "Start ISO or relative (default 24h ago).",
                    },
                    "end": {"type": "string", "description": "End ISO or relative (default now)."},
                    "period": {
                        "type": "string",
                        "description": "5minute|hour|day|week|month|year (default hour).",
                    },
                    "types": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Subset of mean,min,max,sum,change,state,last_reset.",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "get_statistics"},
    },
    {
        "spec": {
            "name": "list_scenes",
            "description": "List Home Assistant scenes.",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "list_scenes"},
    },
    {
        "spec": {
            "name": "activate_scene",
            "description": "Activate a Home Assistant scene by entity_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_id": {
                        "type": "string",
                        "description": "scene.some_name",
                    },
                },
                "required": ["entity_id"],
            },
        },
        "function": {"type": "native", "name": "activate_scene"},
    },
    {
        "spec": {
            "name": "list_scripts",
            "description": "List Home Assistant scripts.",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "list_scripts"},
    },
    {
        "spec": {
            "name": "run_script",
            "description": "Run a Home Assistant script, optionally with variables.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_id": {"type": "string", "description": "script.some_name"},
                    "script_id": {
                        "type": "string",
                        "description": "Script object id without domain, alternative to entity_id.",
                    },
                    "variables": {
                        "type": "object",
                        "description": "Optional variables passed to the script.",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "run_script"},
    },
    {
        "spec": {
            "name": "list_helpers",
            "description": "List input_* helpers (boolean/number/text/select/datetime/button).",
            "parameters": {
                "type": "object",
                "properties": {
                    "domain": {
                        "type": "string",
                        "description": "Optional filter e.g. input_boolean.",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "list_helpers"},
    },
    {
        "spec": {
            "name": "set_helper",
            "description": (
                "Set an input_* helper value. First call with confirm=false to preview; "
                "after user approval call again with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_id": {"type": "string"},
                    "value": {
                        "description": "New value (bool/number/string/option/datetime dict).",
                    },
                    "confirm": {
                        "type": "boolean",
                        "description": "Must be true to apply the change.",
                    },
                },
                "required": ["entity_id"],
            },
        },
        "function": {"type": "native", "name": "set_helper"},
    },
    {
        "spec": {
            "name": "list_areas",
            "description": "List Home Assistant areas/rooms.",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "list_areas"},
    },
    {
        "spec": {
            "name": "get_area_entities",
            "description": (
                "List entities in an area/room (by area name, alias, or area_id). "
                "Use for questions like what is in the bedroom."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "area": {
                        "type": "string",
                        "description": "Area name, alias, or area_id.",
                    },
                    "domain": {
                        "type": "string",
                        "description": "Optional domain filter e.g. light, sensor.",
                    },
                    "include_unavailable": {
                        "type": "boolean",
                        "description": "Include entities without current state (default true).",
                    },
                },
                "required": ["area"],
            },
        },
        "function": {"type": "native", "name": "get_area_entities"},
    },
    {
        "spec": {
            "name": "list_traces",
            "description": (
                "List recent automation/script traces to debug why something ran or did not run."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "domain": {
                        "type": "string",
                        "description": "automation (default) or script.",
                    },
                    "entity_id": {
                        "type": "string",
                        "description": "Optional automation.xxx / script.xxx filter.",
                    },
                    "item_id": {
                        "type": "string",
                        "description": "Optional object id without domain.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max traces (default 20).",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "list_traces"},
    },
    {
        "spec": {
            "name": "get_trace",
            "description": "Get one automation/script trace details by run_id from list_traces.",
            "parameters": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string"},
                    "domain": {
                        "type": "string",
                        "description": "automation (default) or script.",
                    },
                    "entity_id": {"type": "string"},
                    "item_id": {"type": "string"},
                },
                "required": ["run_id"],
            },
        },
        "function": {"type": "native", "name": "get_trace"},
    },
    {
        "spec": {
            "name": "reload_config",
            "description": (
                "Reload Home Assistant YAML/config for a target "
                "(automation, script, scene, template, helpers, core, all). "
                "Preview with confirm=false; apply with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {
                        "type": "string",
                        "description": (
                            "One of: all, core, templates, automation, script, scene, "
                            "template, input_boolean, input_button, input_datetime, "
                            "input_number, input_select, input_text, group, person, zone, "
                            "timer, counter, schedule."
                        ),
                    },
                    "confirm": {
                        "type": "boolean",
                        "description": "Must be true to actually reload.",
                    },
                },
                "required": ["target"],
            },
        },
        "function": {"type": "native", "name": "reload_config"},
    },
    {
        "spec": {
            "name": "list_notify_services",
            "description": "List available Home Assistant notify services and notify entities.",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "list_notify_services"},
    },
    {
        "spec": {
            "name": "send_notification",
            "description": (
                "Send a notification (notify service/entity or persistent_notification). "
                "Preview with confirm=false; send with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {"type": "string"},
                    "title": {"type": "string"},
                    "target": {
                        "type": "string",
                        "description": (
                            "notify.mobile_app_..., notify.xxx, or persistent_notification "
                            "(default persistent_notification)."
                        ),
                    },
                    "data": {
                        "type": "object",
                        "description": "Optional extra notify data payload.",
                    },
                    "confirm": {
                        "type": "boolean",
                        "description": "Must be true to actually send.",
                    },
                },
                "required": ["message"],
            },
        },
        "function": {"type": "native", "name": "send_notification"},
    },
    {
        "spec": {
            "name": "list_calendars",
            "description": "List Home Assistant calendar entities.",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "list_calendars"},
    },
    {
        "spec": {
            "name": "get_calendar_events",
            "description": (
                "Get calendar events in a time range. Use for questions like what is on the schedule tomorrow."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_id": {
                        "type": "string",
                        "description": "Optional calendar.xxx; omit to query all calendars.",
                    },
                    "start": {
                        "type": "string",
                        "description": "Start ISO or relative (default now).",
                    },
                    "end": {
                        "type": "string",
                        "description": "End ISO or relative.",
                    },
                    "duration_hours": {
                        "type": "integer",
                        "description": "If end omitted, hours from start (default 24).",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "get_calendar_events"},
    },
    {
        "spec": {
            "name": "list_tts_engines",
            "description": "List TTS engines/entities and media_player targets for speak_tts.",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "list_tts_engines"},
    },
    {
        "spec": {
            "name": "speak_tts",
            "description": (
                "Speak a message via TTS on a media_player. "
                "Preview with confirm=false; speak with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {"type": "string"},
                    "media_player_entity_id": {
                        "type": "string",
                        "description": "media_player.xxx target speaker.",
                    },
                    "entity_id": {
                        "type": "string",
                        "description": "Optional tts.xxx engine entity.",
                    },
                    "cache": {"type": "boolean", "description": "TTS cache (default true)."},
                    "confirm": {
                        "type": "boolean",
                        "description": "Must be true to actually speak.",
                    },
                },
                "required": ["message", "media_player_entity_id"],
            },
        },
        "function": {"type": "native", "name": "speak_tts"},
    },
    {
        "spec": {
            "name": "list_dashboards",
            "description": "List Home Assistant Lovelace dashboards (url_path, title, mode, editable).",
            "parameters": {"type": "object", "properties": {}},
        },
        "function": {"type": "native", "name": "list_dashboards"},
    },
    {
        "spec": {
            "name": "get_dashboard",
            "description": "Get a dashboard summary (views/pages). Use include_cards=true for card briefs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url_path": {
                        "type": "string",
                        "description": "Dashboard url_path, or 'default'/'lovelace' for Overview.",
                    },
                    "include_cards": {
                        "type": "boolean",
                        "description": "Include brief card lists per view (default false).",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "get_dashboard"},
    },
    {
        "spec": {
            "name": "get_dashboard_view",
            "description": "Get one dashboard view/page and its cards by index, path, or title.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url_path": {"type": "string"},
                    "view_index": {"type": "integer"},
                    "view_path": {"type": "string"},
                    "view_title": {"type": "string"},
                    "include_full_cards": {
                        "type": "boolean",
                        "description": "Return full card JSON (default true).",
                    },
                },
            },
        },
        "function": {"type": "native", "name": "get_dashboard_view"},
    },
    {
        "spec": {
            "name": "update_dashboard",
            "description": (
                "Replace an entire storage-mode dashboard config. Dangerous; prefer view/card tools. "
                "Preview with confirm=false; save with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url_path": {"type": "string"},
                    "config": {
                        "type": "object",
                        "description": "Full Lovelace config object including views[].",
                    },
                    "confirm": {"type": "boolean"},
                },
                "required": ["config"],
            },
        },
        "function": {"type": "native", "name": "update_dashboard"},
    },
    {
        "spec": {
            "name": "update_dashboard_view",
            "description": (
                "Add, update, or delete a dashboard view/page (storage mode only). "
                "Preview with confirm=false; apply with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url_path": {"type": "string"},
                    "action": {
                        "type": "string",
                        "description": "add | update | delete",
                    },
                    "view_index": {"type": "integer"},
                    "view_path": {"type": "string"},
                    "view_title": {"type": "string"},
                    "view": {
                        "type": "object",
                        "description": "View object (title/path/icon/cards) for add/update.",
                    },
                    "confirm": {"type": "boolean"},
                },
                "required": ["action"],
            },
        },
        "function": {"type": "native", "name": "update_dashboard_view"},
    },
    {
        "spec": {
            "name": "update_dashboard_card",
            "description": (
                "Add, update, or delete a card on a dashboard view (storage mode only). "
                "Preview with confirm=false; apply with confirm=true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url_path": {"type": "string"},
                    "action": {
                        "type": "string",
                        "description": "add | update | delete",
                    },
                    "view_index": {"type": "integer"},
                    "view_path": {"type": "string"},
                    "view_title": {"type": "string"},
                    "card_index": {
                        "type": "integer",
                        "description": "Required for update/delete.",
                    },
                    "card": {
                        "type": "object",
                        "description": "Card JSON with at least 'type' for add/update.",
                    },
                    "confirm": {"type": "boolean"},
                },
                "required": ["action"],
            },
        },
        "function": {"type": "native", "name": "update_dashboard_card"},
    },
]
