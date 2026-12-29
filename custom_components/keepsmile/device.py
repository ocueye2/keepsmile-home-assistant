"""BLE connection and shared state for one Keepsmile strip.

State is optimistic: these controllers do not report their current state
back in any documented way, so the integration remembers the last state it
sent (and restores it across restarts) instead of polling.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from bleak import BleakClient
from bleak_retry_connector import establish_connection

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import (
    DEFAULT_BRIGHTNESS,
    DEFAULT_EFFECT_SPEED,
    DEFAULT_RGB,
    IDLE_DISCONNECT_SECONDS,
    PACKET_DELAY_SECONDS,
)
from .protocol import (
    NEW_WRITE_UUID,
    OLD_WRITE_UUID,
    Generation,
    build_packets,
    effects_for,
    generation_from_name,
)

_LOGGER = logging.getLogger(__name__)


class KeepsmileDevice:
    """One strip: connection management plus the last-sent state."""

    def __init__(self, hass: HomeAssistant, address: str, name: str) -> None:
        self.hass = hass
        self.address = address
        self.name = name
        # Confirmed from the GATT table on first connect; the name is a
        # strong hint but the services are the ground truth.
        self.generation: Generation = generation_from_name(name) or Generation.NEW

        self.is_on: bool | None = None
        self.brightness: int = DEFAULT_BRIGHTNESS
        self.rgb: tuple[int, int, int] = DEFAULT_RGB
        self.effect: str | None = None
        self.effect_speed: int = DEFAULT_EFFECT_SPEED
        self.available: bool = False

        self._client: BleakClient | None = None
        self._write_uuid: str | None = None
        self._lock = asyncio.Lock()
        self._idle_handle: asyncio.TimerHandle | None = None
        self._listeners: set[Callable[[], None]] = set()
        self._unregister_callback: Callable[[], None] | None = None

    # -- entity plumbing ----------------------------------------------------

    @property
    def effect_list(self) -> list[str]:
        return list(effects_for(self.generation))

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(listener)

        def _remove() -> None:
            self._listeners.discard(listener)

        return _remove

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    def start(self) -> None:
        """Track advertisements so entities know if the strip is in range."""
        if bluetooth.async_last_service_info(
            self.hass, self.address, connectable=True
        ):
            self.available = True

        @callback
        def _seen(service_info, change) -> None:  # noqa: ANN001 - HA callback
            if not self.available:
                self.available = True
                self._notify()

        self._unregister_callback = bluetooth.async_register_callback(
            self.hass,
            _seen,
            {"address": self.address, "connectable": True},
            bluetooth.BluetoothScanningMode.ACTIVE,
        )

    async def async_stop(self) -> None:
        if self._unregister_callback is not None:
            self._unregister_callback()
            self._unregister_callback = None
        if self._idle_handle is not None:
            self._idle_handle.cancel()
            self._idle_handle = None
        await self._async_disconnect()

    # -- commands ------------------------------------------------------------

    async def async_apply(
        self,
        *,
        on: bool | None = None,
        brightness: int | None = None,
        rgb: tuple[int, int, int] | None = None,
        effect: str | None = None,
        effect_speed: int | None = None,
        clear_effect: bool = False,
    ) -> None:
        """Update the remembered state and push it to the strip."""
        if on is not None:
            self.is_on = on
        if brightness is not None:
            self.brightness = brightness
        if rgb is not None:
            self.rgb = rgb
            # Picking a solid color exits any running effect, like the app.
            self.effect = None
        if effect is not None:
            self.effect = effect
            self.is_on = True
        if clear_effect:
            self.effect = None
        if effect_speed is not None:
            self.effect_speed = effect_speed

        # A speed change only needs sending if an effect is actually running
        # (or the caller also turned the light on in the same call).
        send = self.is_on is not None and (
            on is not None
            or brightness is not None
            or rgb is not None
            or effect is not None
            or clear_effect
            or (effect_speed is not None and self.is_on and self.effect)
        )
        if send:
            packets = build_packets(
                self.generation,
                on=bool(self.is_on),
                brightness=self.brightness,
                rgb=self.rgb,
                effect=self.effect,
                effect_speed=self.effect_speed,
            )
            await self._async_send(packets)
        self._notify()

    # -- BLE -----------------------------------------------------------------

    async def _async_send(self, packets: list[bytes]) -> None:
        async with self._lock:
            client = await self._async_connect()
            assert self._write_uuid is not None
            for index, packet in enumerate(packets):
                _LOGGER.debug("%s -> %s", self.name, packet.hex())
                await client.write_gatt_char(
                    self._write_uuid, packet, response=False
                )
                if index < len(packets) - 1:
                    await asyncio.sleep(PACKET_DELAY_SECONDS)
            self._schedule_idle_disconnect()

    async def _async_connect(self) -> BleakClient:
        if self._client is not None and self._client.is_connected:
            return self._client

        ble_device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if ble_device is None:
            raise HomeAssistantError(
                f"{self.name} ({self.address}) is not in Bluetooth range. "
                "Check the strip has power, close the Keepsmile app, and "
                "make sure Home Assistant (or an ESPHome Bluetooth proxy) "
                "can see it."
            )

        @callback
        def _disconnected(_client: BleakClient) -> None:
            _LOGGER.debug("%s disconnected", self.name)
            self._client = None
            self._write_uuid = None

        try:
            client = await establish_connection(
                BleakClient,
                ble_device,
                self.name,
                disconnected_callback=_disconnected,
                max_attempts=3,
            )
        except Exception as err:
            raise HomeAssistantError(
                f"Could not connect to {self.name} ({self.address}): {err}. "
                "The strip accepts one Bluetooth connection at a time, so "
                "close the Keepsmile app if it is open."
            ) from err

        self._detect_generation(client)
        self._client = client
        return client

    def _detect_generation(self, client: BleakClient) -> None:
        """Pick the write characteristic from the actual GATT table."""
        characteristics = {
            char.uuid.lower()
            for service in client.services
            for char in service.characteristics
        }
        # Prefer the generation the name suggests if a controller somehow
        # exposes both, otherwise trust whichever characteristic exists.
        preferred = (
            (NEW_WRITE_UUID, Generation.NEW)
            if self.generation is Generation.NEW
            else (OLD_WRITE_UUID, Generation.OLD)
        )
        fallback = (
            (OLD_WRITE_UUID, Generation.OLD)
            if self.generation is Generation.NEW
            else (NEW_WRITE_UUID, Generation.NEW)
        )
        for uuid, generation in (preferred, fallback):
            if uuid in characteristics:
                if generation is not self.generation:
                    _LOGGER.info(
                        "%s: name suggested %s but GATT says %s, using %s",
                        self.name,
                        self.generation,
                        generation,
                        generation,
                    )
                    # Effect names differ per generation; drop a stale one.
                    if self.effect not in effects_for(generation):
                        self.effect = None
                self.generation = generation
                self._write_uuid = uuid
                return
        raise HomeAssistantError(
            f"{self.name} ({self.address}) connected but exposes neither "
            f"the KS03~ write characteristic ({NEW_WRITE_UUID}) nor the "
            f"KS03- one ({OLD_WRITE_UUID}). It may be a different Keepsmile "
            "controller generation; please open an issue with its Bluetooth "
            "name and GATT services."
        )

    def _schedule_idle_disconnect(self) -> None:
        if self._idle_handle is not None:
            self._idle_handle.cancel()
        self._idle_handle = self.hass.loop.call_later(
            IDLE_DISCONNECT_SECONDS,
            lambda: self.hass.async_create_task(self._async_disconnect()),
        )

    async def _async_disconnect(self) -> None:
        client, self._client = self._client, None
        self._write_uuid = None
        if client is not None and client.is_connected:
            try:
                await client.disconnect()
            except Exception:  # noqa: BLE001 - best-effort cleanup
                _LOGGER.debug("Error disconnecting %s", self.name, exc_info=True)
