from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.const import UnitOfLength

from .entity import GlutenvrijEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([StraalNumber(entry.runtime_data)])


class StraalNumber(GlutenvrijEntity, RestoreNumber):
    _attr_translation_key = "straal"
    _attr_icon = "mdi:map-marker-radius"
    _attr_native_min_value = 1
    _attr_native_max_value = 50
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER
    _attr_native_unit_of_measurement = UnitOfLength.KILOMETERS

    def __init__(self, coord):
        super().__init__(coord, "straal")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last and last.native_value is not None and last.native_value != self.coordinator._radius:
            await self.coordinator.async_set_location(radius=last.native_value)

    @property
    def native_value(self) -> float:
        return self.coordinator._radius

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_location(radius=value)
        self.async_write_ha_state()
