from homeassistant.components.button import ButtonEntity

from .entity import GlutenvrijEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([VernieuwKnop(entry.runtime_data)])


class VernieuwKnop(GlutenvrijEntity, ButtonEntity):
    _attr_translation_key = "vernieuwen"
    _attr_icon = "mdi:refresh"

    def __init__(self, coord):
        super().__init__(coord, "vernieuwen")

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()
