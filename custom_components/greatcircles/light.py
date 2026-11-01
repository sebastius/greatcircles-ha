"""Light entity: on/off, master brightness, animation as effect, primary colour."""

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

from .api import LampState
from .const import PATH_BRIGHTNESS
from .coordinator import GreatCirclesConfigEntry, GreatCirclesCoordinator
from .entity import GreatCirclesEntity


async def async_setup_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([GreatCirclesLight(entry.runtime_data)])


def primary_color_path(state: LampState) -> str | None:
    """The first colour of the active animation (e.g. /ani/spots/color_a)."""
    if not state.animation:
        return None
    prefix = f"/ani/{state.animation}/"
    paths = [p for p, c in state.controls.items() if c.kind == "color" and p.startswith(prefix)]
    for suffix in ("/color", "/color_a"):
        for p in paths:
            if p.endswith(suffix):
                return p
    return paths[0] if paths else None


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


class GreatCirclesLight(GreatCirclesEntity, LightEntity):
    """The lamp itself."""

    _attr_name = None
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_color_mode = ColorMode.RGB
    _attr_supported_features = LightEntityFeature.EFFECT

    def __init__(self, coordinator: GreatCirclesCoordinator) -> None:
        super().__init__(coordinator, "light")

    @property
    def _captions(self) -> dict[str, str]:
        return {a["key"]: a["caption"] for a in self.coordinator.animations}

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.is_on

    @property
    def brightness(self) -> int | None:
        control = self.coordinator.data.controls.get(PATH_BRIGHTNESS)
        if control is None or control.value is None:
            return None
        return max(1, round(control.value * 255))

    @property
    def effect_list(self) -> list[str]:
        return list(self._captions.values())

    @property
    def effect(self) -> str | None:
        key = self.coordinator.data.animation or self.coordinator.last_animation
        if key is None:
            return None
        return self._captions.get(key, self.coordinator.data.animation_caption)

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        state = self.coordinator.data
        path = primary_color_path(state)
        if path is None:
            return None
        return hex_to_rgb(state.controls[path].value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        lamp = self.coordinator.lamp
        state = self.coordinator.data
        if (effect := kwargs.get(ATTR_EFFECT)) is not None:
            key = next((k for k, c in self._captions.items() if c == effect), effect.lower())
            await self._command(lamp.select_animation(key, self.coordinator.animation_keys))
        elif not state.is_on:
            await self._command(lamp.turn_on())
        if (brightness := kwargs.get(ATTR_BRIGHTNESS)) is not None:
            value = max(0.01, round(brightness / 255, 2))
            await self._command(lamp.set_value(PATH_BRIGHTNESS, value))
        if (rgb := kwargs.get(ATTR_RGB_COLOR)) is not None:
            path = primary_color_path(self.coordinator.data)
            if path is not None:
                await self._command(lamp.set_value(path, "#{:02x}{:02x}{:02x}".format(*rgb)))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._command(self.coordinator.lamp.turn_off())
