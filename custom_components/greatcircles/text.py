"""Text entities for the colour pickers of each animation (#rrggbb)."""

from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import GreatCirclesConfigEntry
from .entity import ControlEntity, iter_controls


async def async_setup_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        GreatCirclesColor(coordinator, control, caption)
        for control, caption in iter_controls(coordinator, "color")
    )


class GreatCirclesColor(ControlEntity, TextEntity):
    """A colour on the lamp page, as a hex string."""

    _attr_mode = TextMode.TEXT
    _attr_native_min = 7
    _attr_native_max = 7
    _attr_pattern = r"^#[0-9a-fA-F]{6}$"
    _attr_icon = "mdi:palette"

    @property
    def native_value(self) -> str | None:
        control = self.control
        return control.value if control else None

    async def async_set_value(self, value: str) -> None:
        await self._command(self.coordinator.lamp.set_value(self._path, value.lower()))
