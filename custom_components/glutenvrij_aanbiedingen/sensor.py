from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import STORE_NAMES
from .entity import GlutenvrijEntity

MAX_ATTR_ITEMS = 25  # houd attributen klein (recorder!)


def _slim(o: dict) -> dict:
    return {k: o.get(k) for k in ("name", "brand", "price", "old_price", "discount_pct",
                                  "promo_text", "valid_to", "image", "url", "is_new")}


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    coord = entry.runtime_data
    stores = list((coord.data or {}).get("stores", {}).keys()) or list(STORE_NAMES)
    async_add_entities([TotaalSensor(coord), NieuwSensor(coord)] + [WinkelSensor(coord, s) for s in stores])


class TotaalSensor(GlutenvrijEntity, SensorEntity):
    _attr_translation_key = "totaal"
    _attr_icon = "mdi:barley-off"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "aanbiedingen"

    def __init__(self, coord):
        super().__init__(coord, "totaal")

    @property
    def native_value(self):
        return self.coordinator.data.get("total")

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data
        return {
            "folder_url": self.coordinator.folder_url,
            "bijgewerkt": d.get("updated"),
            "postcode": d.get("postcode"),
            "straal_km": d.get("radius_km"),
            "per_winkel": {k: s["count"] for k, s in d.get("stores", {}).items()},
        }


class NieuwSensor(GlutenvrijEntity, SensorEntity):
    _attr_translation_key = "nieuw"
    _attr_icon = "mdi:new-box"
    _attr_native_unit_of_measurement = "aanbiedingen"

    def __init__(self, coord):
        super().__init__(coord, "nieuw")

    @property
    def native_value(self):
        return self.coordinator.data.get("new_count")

    @property
    def extra_state_attributes(self):
        new = [o for o in self.coordinator.data.get("offers", []) if o.get("is_new")]
        return {"producten": [f'{o["name"]} ({STORE_NAMES.get(o["store"], o["store"])})' for o in new[:MAX_ATTR_ITEMS]]}


class WinkelSensor(GlutenvrijEntity, SensorEntity):
    _attr_icon = "mdi:store"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "aanbiedingen"

    def __init__(self, coord, store: str):
        super().__init__(coord, f"winkel_{store}")
        self.store = store
        self._attr_name = STORE_NAMES.get(store, store)

    @property
    def _s(self) -> dict:
        return self.coordinator.data.get("stores", {}).get(self.store, {})

    @property
    def available(self) -> bool:
        return super().available and bool(self._s)

    @property
    def native_value(self):
        return self._s.get("count")

    @property
    def extra_state_attributes(self):
        run = self._s.get("run") or {}
        items = [o for o in self.coordinator.data.get("offers", []) if o["store"] == self.store]
        return {
            "filialen_dichtbij": self._s.get("nearby", []),
            "laatste_run": run.get("last_run"),
            "run_ok": run.get("ok"),
            "fout": run.get("error"),
            "experimenteel": self._s.get("experimental"),
            "aanbiedingen": [_slim(o) for o in items[:MAX_ATTR_ITEMS]],
            "folder_url": f"{self.coordinator.base_url}/?winkel={self.store}",
        }
