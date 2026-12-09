from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, PANEL_URL
from .coordinator import GlutenvrijCoordinator


class GlutenvrijEntity(CoordinatorEntity[GlutenvrijCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: GlutenvrijCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name="Glutenvrije aanbiedingen",
            manufacturer="HumAssist",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"homeassistant://{PANEL_URL}",
        )
