"""Buttons: next/previous animation and re-scanning the animation list."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import LampError
from .const import CONF_ANIMATIONS, PATH_NEXT, PATH_PREVIOUS
from .coordinator import GreatCirclesConfigEntry, GreatCirclesCoordinator
from .entity import GreatCirclesEntity


async def async_setup_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    async_add_entities([
        StepButton(coordinator, PATH_NEXT, "next_animation", "mdi:skip-next"),
        StepButton(coordinator, PATH_PREVIOUS, "previous_animation", "mdi:skip-previous"),
        RescanButton(coordinator),
    ])


class StepButton(GreatCirclesEntity, ButtonEntity):
    """Go to the next/previous animation (only works while the lamp is on)."""

    def __init__(self, coordinator: GreatCirclesCoordinator, path: str, key: str, icon: str) -> None:
        super().__init__(coordinator, key)
        self._path = path
        self._attr_translation_key = key
        self._attr_icon = icon

    async def async_press(self) -> None:
        await self._command(self.coordinator.lamp.post(self._path))


class RescanButton(GreatCirclesEntity, ButtonEntity):
    """Re-discover animations and their settings (e.g. after a firmware update)."""

    _attr_translation_key = "rescan"
    _attr_icon = "mdi:refresh"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: GreatCirclesCoordinator) -> None:
        super().__init__(coordinator, "rescan")

    async def async_press(self) -> None:
        try:
            animations = await self.coordinator.lamp.scan()
        except LampError as err:
            raise HomeAssistantError(f"Great Circles lamp: {err}") from err
        entry = self.coordinator.config_entry
        # The update listener reloads the entry, which (re)creates the entities.
        self.hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_ANIMATIONS: animations})
