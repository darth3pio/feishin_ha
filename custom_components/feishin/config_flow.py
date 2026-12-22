"""Config flow and reconfigure flow for the Feishin integration."""

import asyncio
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (ConfigEntry, ConfigFlow,
                                          ConfigFlowResult)
from homeassistant.const import (CONF_HOST, CONF_PASSWORD, CONF_PORT,
                                 CONF_USERNAME)
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DEFAULT_PORT, DOMAIN


def _candidate_hosts(raw_host: str) -> list[str]:
    """Return ordered host candidates, appending .local for bare hostnames."""
    cleaned = raw_host.strip().rstrip(".")
    if not cleaned:
        return []
    if "." not in cleaned and ":" not in cleaned:
        return [cleaned, f"{cleaned}.local"]
    return [cleaned]


class FeishinConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle initial setup and in-place reconfiguration for Feishin."""

    VERSION = 1

    async def _async_resolve_working_host(
        self, raw_host: str, port: int
    ) -> str | None:
        """Probe candidate hosts via WebSocket and return the first reachable host."""
        session = async_get_clientsession(self.hass)
        for candidate in _candidate_hosts(raw_host):
            try:
                async with asyncio.timeout(3):
                    async with session.ws_connect(
                        f"ws://{candidate}:{port}/"
                    ):
                        return candidate
            except Exception:
                continue
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial user setup step and validate the WebSocket connection."""
        errors: dict[str, str] = {}

        if user_input is not None:
            raw_host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            resolved_host = await self._async_resolve_working_host(
                raw_host, port
            )

            if resolved_host is None:
                errors["base"] = "cannot_connect"
            else:
                display_name = raw_host.removesuffix(".local")
                return self.async_create_entry(
                    title=f"Feishin ({display_name})",
                    data={
                        CONF_HOST: resolved_host,
                        CONF_PORT: port,
                        CONF_USERNAME: user_input.get(CONF_USERNAME, ""),
                        CONF_PASSWORD: user_input.get(CONF_PASSWORD, ""),
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                    vol.Optional(CONF_USERNAME, default=""): str,
                    vol.Optional(CONF_PASSWORD, default=""): str,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow updating host, port, or credentials in place without removing the device."""
        entry: ConfigEntry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            raw_host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            resolved_host = await self._async_resolve_working_host(
                raw_host, port
            )

            if resolved_host is None:
                errors["base"] = "cannot_connect"
            else:
                display_name = raw_host.removesuffix(".local")
                return self.async_update_reload_and_abort(
                    entry,
                    title=f"Feishin ({display_name})",
                    data_updates={
                        CONF_HOST: resolved_host,
                        CONF_PORT: port,
                        CONF_USERNAME: user_input.get(CONF_USERNAME, ""),
                        CONF_PASSWORD: user_input.get(CONF_PASSWORD, ""),
                    },
                )

        default_host = entry.data.get(CONF_HOST, "").removesuffix(".local")
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=default_host): str,
                    vol.Required(
                        CONF_PORT, default=entry.data.get(CONF_PORT, DEFAULT_PORT)
                    ): int,
                    vol.Optional(
                        CONF_USERNAME, default=entry.data.get(CONF_USERNAME, "")
                    ): str,
                    vol.Optional(
                        CONF_PASSWORD, default=entry.data.get(CONF_PASSWORD, "")
                    ): str,
                }
            ),
            errors=errors,
        )
