from __future__ import annotations

from pathlib import Path

import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.typing import ConfigType

from .const import CONF_POSTCODE_ENTITY, CONF_RADIUS_ENTITY, DOMAIN, PANEL_URL, STATIC_URL
from .coordinator import GlutenvrijCoordinator

PLATFORMS = [Platform.SENSOR, Platform.BUTTON, Platform.TEXT, Platform.NUMBER]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
type GlutenvrijConfigEntry = ConfigEntry[GlutenvrijCoordinator]


def _coordinator(hass: HomeAssistant) -> GlutenvrijCoordinator | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/data"})
@callback
def ws_data(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _coordinator(hass)
    if not coord:
        connection.send_error(msg["id"], "not_loaded", "Integratie niet geladen")
        return
    connection.send_result(msg["id"], {**(coord.data or {}), "refreshing": coord.refreshing})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/refresh"})
@websocket_api.async_response
async def ws_refresh(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _coordinator(hass)
    if coord:
        hass.async_create_task(coord.async_request_refresh())
    connection.send_result(msg["id"], {"started": bool(coord)})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    websocket_api.async_register_command(hass, ws_data)
    websocket_api.async_register_command(hass, ws_refresh)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: GlutenvrijConfigEntry) -> bool:
    coordinator = GlutenvrijCoordinator(hass, entry)
    await coordinator.async_load()  # opgeslagen data direct tonen
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Eerste scrape op de achtergrond, zodat HA-opstart niet wacht op ~150 verzoeken
    entry.async_create_background_task(hass, coordinator.async_refresh(), f"{DOMAIN}_eerste_ophaalronde")

    helpers = [e for k in (CONF_POSTCODE_ENTITY, CONF_RADIUS_ENTITY) if (e := coordinator.opts.get(k))]
    if helpers:
        @callback
        def _helper_changed(event: Event) -> None:
            hass.async_create_task(coordinator.async_rebuild())

        entry.async_on_unload(async_track_state_change_event(hass, helpers, _helper_changed))

    if PANEL_URL not in hass.data.get(frontend.DATA_PANELS, {}):
        await panel_custom.async_register_panel(
            hass,
            webcomponent_name="glutenvrij-panel",
            frontend_url_path=PANEL_URL,
            module_url=f"{STATIC_URL}/glutenvrij-panel.js?v=0.3.0",
            sidebar_title="Glutenvrij",
            sidebar_icon="mdi:barley-off",
            require_admin=False,
            config={},
        )

    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: GlutenvrijConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        frontend.async_remove_panel(hass, PANEL_URL)
    return ok
