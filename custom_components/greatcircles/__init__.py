"""The Brainsmoke Great Circles integration."""

from __future__ import annotations

from pathlib import Path

from aiohttp import CookieJar

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_API_KEY, CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import GreatCirclesLamp
from .const import DOMAIN
from .coordinator import GreatCirclesConfigEntry, GreatCirclesCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

FRONTEND_URL = f"/{DOMAIN}/frontend"

PLATFORMS = [Platform.BUTTON, Platform.LIGHT, Platform.NUMBER, Platform.SELECT, Platform.SWITCH, Platform.TEXT]


def create_lamp(hass: HomeAssistant, host: str, api_key: str | None) -> GreatCirclesLamp:
    """Lamp client with its own cookie jar (needed for the CSRF cookie on a bare IP)."""
    session = async_create_clientsession(hass, cookie_jar=CookieJar(unsafe=True))
    return GreatCirclesLamp(session, host, api_key)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the colour-picker row for dashboards (custom:greatcircles-color-row)."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(Path(__file__).parent / "frontend"), cache_headers=False)]
    )
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{FRONTEND_URL}/greatcircles-color-row.js?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry) -> bool:
    lamp = create_lamp(hass, entry.data[CONF_HOST], entry.data.get(CONF_API_KEY))
    coordinator = GreatCirclesCoordinator(hass, entry, lamp)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(coordinator.stop_auto)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: GreatCirclesConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: GreatCirclesConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
