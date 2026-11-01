"""Number entities: gamma and the sliders of each animation."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode, RestoreNumber
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DEFAULT_AUTO_INTERVAL, MAX_AUTO_INTERVAL, MIN_AUTO_INTERVAL, PATH_GAMMA
from .coordinator import GreatCirclesConfigEntry, GreatCirclesCoordinator
from .entity import ControlEntity, GreatCirclesEntity, iter_controls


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
    entities.append(AutoIntervalNumber(coordinator))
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


class AutoIntervalNumber(GreatCirclesEntity, RestoreNumber):
    """How long each animation runs when auto-advance is on."""

    _attr_translation_key = "auto_interval"
    _attr_icon = "mdi:timer-outline"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = MIN_AUTO_INTERVAL
    _attr_native_max_value = MAX_AUTO_INTERVAL
    _attr_native_step = 5
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS

    def __init__(self, coordinator: GreatCirclesCoordinator) -> None:
        super().__init__(coordinator, "auto_interval")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        value = last.native_value if last and last.native_value is not None else DEFAULT_AUTO_INTERVAL
        self.coordinator.set_auto(interval=value)

    @property
    def native_value(self) -> float:
        return self.coordinator.auto_interval

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.set_auto(interval=value)
        self.async_write_ha_state()
