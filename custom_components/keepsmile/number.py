"""Effect-speed number entity (the light entity has no speed control)."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import KeepsmileConfigEntry
from .entity import KeepsmileEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KeepsmileConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([KeepsmileEffectSpeed(entry.runtime_data)])


class KeepsmileEffectSpeed(KeepsmileEntity, NumberEntity, RestoreEntity):
    _attr_name = "Effect speed"
    _attr_icon = "mdi:speedometer"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "%"

    def __init__(self, device) -> None:  # noqa: ANN001
        super().__init__(device)
        self._attr_unique_id = f"{device.address}_effect_speed"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                self._device.effect_speed = int(float(last_state.state))
            except (TypeError, ValueError):
                pass

    @property
    def native_value(self) -> int:
        return self._device.effect_speed

    async def async_set_native_value(self, value: float) -> None:
        await self._device.async_apply(effect_speed=int(value))
