"""Config flow: one entry per lamp, so a second or third lamp is just 'Add device'."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_NAME

from . import create_lamp
from .api import LampAuthError, LampError
from .const import CONF_ANIMATIONS, DOMAIN


def _unique_id(host: str) -> str:
    host = host.strip().lower().rstrip("/")
    return host.split("://", 1)[-1]


class GreatCirclesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a Great Circles lamp by IP address."""

    VERSION = 1

    async def _validate(self, user_input: dict[str, Any], errors: dict[str, str]) -> list | None:
        lamp = create_lamp(self.hass, user_input[CONF_HOST], user_input.get(CONF_API_KEY))
        try:
            # Cycles once through all animations: also proves we may control it.
            return await lamp.scan()
        except LampAuthError:
            errors["base"] = "invalid_auth"
        except LampError:
            errors["base"] = "cannot_connect"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(_unique_id(user_input[CONF_HOST]))
            self._abort_if_unique_id_configured()
            animations = await self._validate(user_input, errors)
            if animations is not None:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={
                        CONF_HOST: user_input[CONF_HOST].strip(),
                        CONF_API_KEY: user_input.get(CONF_API_KEY) or None,
                        CONF_ANIMATIONS: animations,
                    },
                )
        user_input = user_input or {}
        schema = vol.Schema({
            vol.Required(CONF_NAME, default=user_input.get(CONF_NAME, "Great Circles")): str,
            vol.Required(CONF_HOST, default=user_input.get(CONF_HOST, "")): str,
            vol.Optional(CONF_API_KEY, default=user_input.get(CONF_API_KEY, "")): str,
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change IP address or API key of an existing lamp."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            animations = await self._validate(user_input, errors)
            if animations is not None:
                return self.async_update_reload_and_abort(
                    entry,
                    data={
                        CONF_HOST: user_input[CONF_HOST].strip(),
                        CONF_API_KEY: user_input.get(CONF_API_KEY) or None,
                        CONF_ANIMATIONS: animations,
                    },
                )
        schema = vol.Schema({
            vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str,
            vol.Optional(CONF_API_KEY, default=entry.data.get(CONF_API_KEY) or ""): str,
        })
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)
