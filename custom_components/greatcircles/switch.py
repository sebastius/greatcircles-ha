"""Switch: automatically go to the next animation after a set time."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .coordinator import GreatCirclesConfigEntry, GreatCirclesCoordinator
from .entity import GreatCirclesEntity


async def async_setup_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([AutoAdvanceSwitch(entry.runtime_data)])


class AutoAdvanceSwitch(GreatCirclesEntity, SwitchEntity, RestoreEntity):
    """While on (and the lamp is on), step to the next animation every interval."""

    _attr_translation_key = "auto_advance"
    _attr_icon = "mdi:play-box-multiple-outline"

    def __init__(self, coordinator: GreatCirclesCoordinator) -> None:
        super().__init__(coordinator, "auto_advance")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self.coordinator.set_auto(enabled=last.state == STATE_ON)

    @property
    def is_on(self) -> bool:
        return self.coordinator.auto_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.set_auto(enabled=True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.set_auto(enabled=False)
        self.async_write_ha_state()
