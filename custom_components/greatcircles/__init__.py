"""The Brainsmoke Great Circles integration."""

from __future__ import annotations

from aiohttp import CookieJar

from homeassistant.const import CONF_API_KEY, CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import GreatCirclesLamp
from .coordinator import GreatCirclesConfigEntry, GreatCirclesCoordinator

PLATFORMS = [Platform.BUTTON, Platform.LIGHT, Platform.NUMBER, Platform.SELECT, Platform.TEXT]


def create_lamp(hass: HomeAssistant, host: str, api_key: str | None) -> GreatCirclesLamp:
    """Lamp client with its own cookie jar (needed for the CSRF cookie on a bare IP)."""
    session = async_create_clientsession(hass, cookie_jar=CookieJar(unsafe=True))
    return GreatCirclesLamp(session, host, api_key)


async def async_setup_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry) -> bool:
    lamp = create_lamp(hass, entry.data[CONF_HOST], entry.data.get(CONF_API_KEY))
    coordinator = GreatCirclesCoordinator(hass, entry, lamp)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: GreatCirclesConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
