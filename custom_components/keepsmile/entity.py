"""Base entity shared by the Keepsmile light and number entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .device import KeepsmileDevice


class KeepsmileEntity(Entity):
    """Entity tied to one strip, updated via device listeners."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, device: KeepsmileDevice) -> None:
        self._device = device
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, device.address)},
            identifiers={(DOMAIN, device.address)},
            manufacturer="Keepsmile",
            model="KS03 LED strip",
            name=device.name,
        )

    @property
    def available(self) -> bool:
        return self._device.available

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._device.add_listener(self.async_write_ha_state))
