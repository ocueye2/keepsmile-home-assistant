"""Keepsmile LED strip integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_ADDRESS, CONF_NAME, DOMAIN
from .device import KeepsmileDevice

PLATFORMS = [Platform.LIGHT, Platform.NUMBER]

type KeepsmileConfigEntry = ConfigEntry[KeepsmileDevice]


async def async_setup_entry(hass: HomeAssistant, entry: KeepsmileConfigEntry) -> bool:
    device = KeepsmileDevice(
        hass,
        entry.data[CONF_ADDRESS],
        entry.data.get(CONF_NAME) or entry.title,
    )
    entry.runtime_data = device
    device.start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KeepsmileConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded
