"""Diagnostics for the Keepsmile integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import KeepsmileConfigEntry
from .const import CONF_ADDRESS

TO_REDACT = {CONF_ADDRESS}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: KeepsmileConfigEntry
) -> dict[str, Any]:
    device = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "device": {
            "name": device.name,
            "generation": str(device.generation),
            "available": device.available,
            "is_on": device.is_on,
            "brightness": device.brightness,
            "rgb": device.rgb,
            "effect": device.effect,
            "effect_speed": device.effect_speed,
        },
    }
