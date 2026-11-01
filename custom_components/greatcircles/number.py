"""Number entities: gamma and the sliders of each animation."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import PATH_GAMMA
from .coordinator import GreatCirclesConfigEntry, GreatCirclesCoordinator
from .entity import ControlEntity, iter_controls


async def async_setup_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    entities = [
        GreatCirclesNumber(coordinator, control, caption)
        for control, caption in iter_controls(coordinator, "slider")
    ]
    gamma = coordinator.data.controls.get(PATH_GAMMA)
    if gamma is not None:
        entity = GreatCirclesNumber(coordinator, gamma.as_dict())
        entity._attr_entity_category = EntityCategory.CONFIG
        entities.append(entity)
    async_add_entities(entities)


class GreatCirclesNumber(ControlEntity, NumberEntity):
    """A slider on the lamp page."""

    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: GreatCirclesCoordinator, control: dict, animation_caption: str | None = None) -> None:
        super().__init__(coordinator, control, animation_caption)
        self._attr_native_min_value = control["min"]
        self._attr_native_max_value = control["max"]
        self._attr_native_step = control["step"]
        self._is_int = all(float(control[k]).is_integer() for k in ("min", "max", "step"))

    @property
    def native_value(self) -> float | None:
        control = self.control
        return control.value if control else None

    async def async_set_native_value(self, value: float) -> None:
        await self._command(self.coordinator.lamp.set_value(self._path, int(round(value)) if self._is_int else value))
