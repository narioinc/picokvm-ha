"""Diagnostics support for the Luckfox PicoKVM integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import PicoKVMConfigEntry
from .const import CONF_PASSWORD

TO_REDACT = {CONF_PASSWORD}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PicoKVMConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a Luckfox PicoKVM config entry."""
    coordinator = entry.runtime_data
    return {
        "entry": {
            "title": entry.title,
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "device_id": coordinator.device_id,
        "last_update_success": coordinator.last_update_success,
        "data": asdict(coordinator.data) if coordinator.data is not None else None,
    }
