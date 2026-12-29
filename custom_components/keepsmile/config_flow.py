"""Config flow: Bluetooth discovery, picking a seen strip, or manual MAC."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONF_ADDRESS, CONF_NAME, DOMAIN
from .protocol import SERVICE_UUIDS, is_keepsmile_name

_MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")
_MANUAL = "__manual__"


def _normalize_address(address: str) -> str:
    return address.strip().upper().replace("-", ":")


class KeepsmileConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._discovered: dict[str, str] = {}  # address -> advertised name
        self._pending_address: str | None = None
        self._pending_name: str | None = None

    # -- Bluetooth discovery -------------------------------------------------

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self._pending_address = discovery_info.address
        self._pending_name = discovery_info.name or "Keepsmile LED"
        self.context["title_placeholders"] = {"name": self._pending_name}
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            assert self._pending_address is not None
            return self.async_create_entry(
                title=self._pending_name or "Keepsmile LED",
                data={
                    CONF_ADDRESS: self._pending_address,
                    CONF_NAME: self._pending_name,
                },
            )
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={"name": self._pending_name or ""},
        )

    # -- Manual add ------------------------------------------------------------

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            choice = user_input[CONF_ADDRESS]
            if choice == _MANUAL:
                return await self.async_step_manual()
            await self.async_set_unique_id(choice)
            self._abort_if_unique_id_configured()
            name = self._discovered.get(choice, "Keepsmile LED")
            return self.async_create_entry(
                title=name, data={CONF_ADDRESS: choice, CONF_NAME: name}
            )

        configured = {
            entry.unique_id
            for entry in self._async_current_entries(include_ignore=False)
        }
        self._discovered = {}
        for info in async_discovered_service_info(self.hass, connectable=True):
            if info.address in configured:
                continue
            service_uuids = {uuid.lower() for uuid in info.service_uuids}
            if is_keepsmile_name(info.name) or service_uuids & set(SERVICE_UUIDS):
                self._discovered[info.address] = info.name or "Keepsmile LED"

        options = {
            address: f"{name} ({address})"
            for address, name in sorted(self._discovered.items())
        }
        options[_MANUAL] = "Enter a Bluetooth address manually…"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(options)}),
            errors=errors,
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip()
            if not _MAC_RE.match(address):
                errors[CONF_ADDRESS] = "invalid_address"
            else:
                address = _normalize_address(address)
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                name = (user_input.get(CONF_NAME) or "").strip() or "Keepsmile LED"
                return self.async_create_entry(
                    title=name, data={CONF_ADDRESS: address, CONF_NAME: name}
                )
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): str,
                    vol.Optional(CONF_NAME): str,
                }
            ),
            errors=errors,
        )
