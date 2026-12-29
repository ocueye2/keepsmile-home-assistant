"""Keepsmile light entity: on/off, brightness, RGB, built-in effects."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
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
    async_add_entities([KeepsmileLight(entry.runtime_data)])


class KeepsmileLight(KeepsmileEntity, LightEntity, RestoreEntity):
    _attr_name = None  # Use the device name.
    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_supported_features = LightEntityFeature.EFFECT

    def __init__(self, device) -> None:  # noqa: ANN001
        super().__init__(device)
        self._attr_unique_id = f"{device.address}_light"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # The strip never reports state, so restore the last state we sent.
        if (last_state := await self.async_get_last_state()) is not None:
            device = self._device
            if device.is_on is None:
                device.is_on = last_state.state == "on"
            attrs = last_state.attributes
            if isinstance(attrs.get("brightness"), int):
                device.brightness = attrs["brightness"]
            rgb = attrs.get("rgb_color")
            if isinstance(rgb, (list, tuple)) and len(rgb) == 3:
                device.rgb = tuple(int(c) for c in rgb)  # type: ignore[assignment]
            if attrs.get("effect") in device.effect_list:
                device.effect = attrs["effect"]

    @property
    def is_on(self) -> bool | None:
        return self._device.is_on

    @property
    def brightness(self) -> int:
        return self._device.brightness

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        return self._device.rgb

    @property
    def effect(self) -> str | None:
        return self._device.effect

    @property
    def effect_list(self) -> list[str]:
        return self._device.effect_list

    async def async_turn_on(self, **kwargs: Any) -> None:
        rgb = kwargs.get(ATTR_RGB_COLOR)
        await self._device.async_apply(
            on=True,
            brightness=kwargs.get(ATTR_BRIGHTNESS),
            rgb=tuple(rgb) if rgb is not None else None,
            effect=kwargs.get(ATTR_EFFECT),
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._device.async_apply(on=False)
