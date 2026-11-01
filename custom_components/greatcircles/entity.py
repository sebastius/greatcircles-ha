"""Base entity for Great Circles."""

from __future__ import annotations

from typing import Any

from homeassistant.const import CONF_HOST, EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Control, LampError
from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import GreatCirclesCoordinator


class GreatCirclesEntity(CoordinatorEntity[GreatCirclesCoordinator]):
    """Common device info and command helper."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: GreatCirclesCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        host = entry.data[CONF_HOST]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=MODEL,
            configuration_url=host if "://" in host else f"http://{host}",
        )

    async def _command(self, coro) -> None:
        try:
            state = await coro
        except LampError as err:
            raise HomeAssistantError(f"Great Circles lamp: {err}") from err
        self.coordinator.push(state)


class ControlEntity(GreatCirclesEntity):
    """Entity bound to one form control on the lamp page.

    Animation-specific controls only exist on the page while that animation
    is active, so they are unavailable otherwise.
    """

    def __init__(self, coordinator: GreatCirclesCoordinator, control: dict[str, Any],
                 animation_caption: str | None = None) -> None:
        super().__init__(coordinator, control["path"].strip("/").replace("/", "_"))
        self._path: str = control["path"]
        self._static = control
        caption = (control.get("caption") or self._path.rsplit("/", 1)[-1]).strip()
        caption = caption[:1].upper() + caption[1:]
        if animation_caption:
            self._attr_name = f"{animation_caption} {caption}"
            self._attr_entity_category = EntityCategory.CONFIG
        else:
            self._attr_name = caption

    @property
    def control(self) -> Control | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.controls.get(self._path)

    @property
    def available(self) -> bool:
        return super().available and self.control is not None


def iter_controls(coordinator: GreatCirclesCoordinator, kind: str):
    """Yield (control, animation caption) for all known animation controls of a kind."""
    for animation in coordinator.animations:
        for control in animation["controls"]:
            if control["kind"] == kind:
                yield control, animation["caption"]
