from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_POSTCODE_ENTITY, CONF_RADIUS_ENTITY, CONF_SCAN_MINUTES, CONF_TOKEN, CONF_URL,
    DEFAULT_SCAN_MINUTES, DOMAIN, EVENT_NEW,
)

_LOGGER = logging.getLogger(__name__)


class GlutenvrijCoordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        minutes = entry.options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(minutes=minutes))
        self.entry = entry
        self.base_url = entry.data[CONF_URL].rstrip("/")
        self._known: set[str] | None = None

    def _helper(self, key: str) -> str | None:
        ent = self.entry.options.get(key, self.entry.data.get(key))
        st = self.hass.states.get(ent) if ent else None
        if st and st.state not in ("unknown", "unavailable", ""):
            return st.state
        return None

    @property
    def params(self) -> dict:
        p = {}
        if pc := self._helper(CONF_POSTCODE_ENTITY):
            p["postcode"] = pc
        if r := self._helper(CONF_RADIUS_ENTITY):
            p["radius"] = r
        return p

    @property
    def folder_url(self) -> str:
        q = "&".join(f"{k}={v}" for k, v in self.params.items())
        return f"{self.base_url}/" + (f"?{q}" if q else "")

    async def _async_update_data(self) -> dict:
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(f"{self.base_url}/api/offers", params=self.params, timeout=60) as r:
                r.raise_for_status()
                data = await r.json()
        except Exception as err:
            raise UpdateFailed(f"Backend niet bereikbaar: {err}") from err

        keys = {o["key"] for o in data.get("offers", [])}
        if self._known is not None:
            new = [o for o in data["offers"] if o["key"] not in self._known]
            if new:
                self.hass.bus.async_fire(EVENT_NEW, {
                    "aantal": len(new),
                    "winkels": sorted({o["store"] for o in new}),
                    "producten": [f'{o["name"]} ({o["store"]})' for o in new[:15]],
                    "folder_url": self.folder_url,
                })
        self._known = keys
        return data

    async def async_refresh_backend(self) -> None:
        session = async_get_clientsession(self.hass)
        headers = {}
        if tok := self.entry.data.get(CONF_TOKEN):
            headers["Authorization"] = f"Bearer {tok}"
        async with session.post(f"{self.base_url}/api/refresh", headers=headers, timeout=30) as r:
            r.raise_for_status()
