"""Polling coordinator for one Great Circles lamp."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import GreatCirclesLamp, LampError, LampState
from .const import CONF_ANIMATIONS, DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type GreatCirclesConfigEntry = ConfigEntry[GreatCirclesCoordinator]


class GreatCirclesCoordinator(DataUpdateCoordinator[LampState]):
    """Keeps the lamp state and remembers the last active animation."""

    config_entry: GreatCirclesConfigEntry

    def __init__(self, hass: HomeAssistant, entry: GreatCirclesConfigEntry, lamp: GreatCirclesLamp) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=SCAN_INTERVAL,
        )
        self.lamp = lamp
        self.last_animation: str | None = None

    @property
    def animations(self) -> list[dict[str, Any]]:
        """Animations discovered during setup (firmware order)."""
        return self.config_entry.data.get(CONF_ANIMATIONS, [])

    @property
    def animation_keys(self) -> list[str]:
        return [a["key"] for a in self.animations]

    async def _async_update_data(self) -> LampState:
        try:
            state = await self.lamp.get_state()
        except LampError as err:
            raise UpdateFailed(str(err)) from err
        return self._track(state)

    def _track(self, state: LampState) -> LampState:
        if state.animation:
            self.last_animation = state.animation
        return state

    def push(self, state: LampState) -> None:
        """Use the page returned by a command as the new state."""
        self.async_set_updated_data(self._track(state))
