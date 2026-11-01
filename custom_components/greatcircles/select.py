"""Select entities: the active animation and each animation's multiple-choice options."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import GreatCirclesConfigEntry, GreatCirclesCoordinator
from .entity import ControlEntity, GreatCirclesEntity, iter_controls


async def async_setup_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    entities: list[SelectEntity] = [AnimationSelect(coordinator)]
    entities.extend(
        ChoiceSelect(coordinator, control, caption)
        for control, caption in iter_controls(coordinator, "multiple_choice")
    )
    async_add_entities(entities)


class AnimationSelect(GreatCirclesEntity, SelectEntity):
    """Pick the animation (pattern); selecting one also switches the lamp on."""

    _attr_translation_key = "animation"
    _attr_icon = "mdi:animation-play"

    def __init__(self, coordinator: GreatCirclesCoordinator) -> None:
        super().__init__(coordinator, "animation")

    @property
    def options(self) -> list[str]:
        return [a["caption"] for a in self.coordinator.animations]

    @property
    def current_option(self) -> str | None:
        key = self.coordinator.data.animation or self.coordinator.last_animation
        return next((a["caption"] for a in self.coordinator.animations if a["key"] == key), None)

    async def async_select_option(self, option: str) -> None:
        key = next(a["key"] for a in self.coordinator.animations if a["caption"] == option)
        await self._command(self.coordinator.lamp.select_animation(key, self.coordinator.animation_keys))


class ChoiceSelect(ControlEntity, SelectEntity):
    """A row of buttons on the lamp page (e.g. waveform, illuminate)."""

    def __init__(self, coordinator: GreatCirclesCoordinator, control: dict, animation_caption: str | None = None) -> None:
        super().__init__(coordinator, control, animation_caption)
        self._attr_options = list(control["choices"])

    @property
    def current_option(self) -> str | None:
        control = self.control
        if control is None or control.value is None:
            return None
        return self._attr_options[control.value]

    async def async_select_option(self, option: str) -> None:
        await self._command(self.coordinator.lamp.set_value(self._path, self._attr_options.index(option)))
