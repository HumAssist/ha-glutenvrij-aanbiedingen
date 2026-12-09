from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.helpers.restore_state import RestoreEntity

from .entity import GlutenvrijEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PostcodeText(entry.runtime_data)])


class PostcodeText(GlutenvrijEntity, TextEntity, RestoreEntity):
    _attr_translation_key = "postcode"
    _attr_icon = "mdi:map-marker"
    _attr_mode = TextMode.TEXT
    _attr_native_min = 0
    _attr_native_max = 7
    _attr_pattern = r"^(\d{4} ?[A-Za-z]{2})?$"

    def __init__(self, coord):
        super().__init__(coord, "postcode")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state not in ("unknown", "unavailable") and last.state != (self.coordinator._postcode or ""):
            await self.coordinator.async_set_location(postcode=last.state)

    @property
    def native_value(self) -> str:
        return self.coordinator._postcode or ""

    async def async_set_value(self, value: str) -> None:
        await self.coordinator.async_set_location(postcode=value)
        self.async_write_ha_state()
