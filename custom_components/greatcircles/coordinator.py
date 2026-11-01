"""Polling coordinator for one Great Circles lamp."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import GreatCirclesLamp, LampError, LampState
from .const import CONF_ANIMATIONS, DEFAULT_AUTO_INTERVAL, DOMAIN, PATH_NEXT, SCAN_INTERVAL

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
        # Auto-advance lives in HA, not in the lamp; the switch and number
        # entities restore these after a restart.
        self.auto_enabled = False
        self.auto_interval: float = DEFAULT_AUTO_INTERVAL
        self._auto_unsub: CALLBACK_TYPE | None = None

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
        if state.animation and state.animation != self.last_animation:
            # Any change (auto, HA or the lamp's own buttons) restarts the countdown.
            self.schedule_auto()
        if state.animation:
            self.last_animation = state.animation
        return state

    @callback
    def set_auto(self, enabled: bool | None = None, interval: float | None = None) -> None:
        """Change auto-advance settings and restart the countdown."""
        if enabled is not None:
            self.auto_enabled = enabled
        if interval is not None:
            self.auto_interval = interval
        self.schedule_auto()

    @callback
    def schedule_auto(self) -> None:
        self.stop_auto()
        if self.auto_enabled:
            self._auto_unsub = async_call_later(self.hass, self.auto_interval, self._auto_next)

    @callback
    def stop_auto(self) -> None:
        if self._auto_unsub is not None:
            self._auto_unsub()
            self._auto_unsub = None

    async def _auto_next(self, _now: Any) -> None:
        self._auto_unsub = None
        if self.data is not None and self.data.is_on:
            try:
                self.push(await self.lamp.post(PATH_NEXT))
            except LampError as err:
                _LOGGER.warning("Auto-advance failed: %s", err)
        # push() reschedules when the animation changed; make sure we keep going otherwise.
        if self._auto_unsub is None:
            self.schedule_auto()

    def push(self, state: LampState) -> None:
        """Use the page returned by a command as the new state."""
        self.async_set_updated_data(self._track(state))
