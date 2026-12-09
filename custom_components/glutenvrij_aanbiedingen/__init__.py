from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from .const import CONF_POSTCODE_ENTITY, CONF_RADIUS_ENTITY
from .coordinator import GlutenvrijCoordinator

PLATFORMS = [Platform.SENSOR, Platform.BUTTON]
type GlutenvrijConfigEntry = ConfigEntry[GlutenvrijCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: GlutenvrijConfigEntry) -> bool:
    coordinator = GlutenvrijCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    helpers = [e for k in (CONF_POSTCODE_ENTITY, CONF_RADIUS_ENTITY)
               if (e := entry.options.get(k, entry.data.get(k)))]
    if helpers:
        @callback
        def _helper_changed(event: Event) -> None:
            hass.async_create_task(coordinator.async_request_refresh())

        entry.async_on_unload(async_track_state_change_event(hass, helpers, _helper_changed))

    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: GlutenvrijConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
