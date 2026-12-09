from datetime import date, timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.glutenvrij_aanbiedingen.const import DOMAIN, EVENT_NEW
from custom_components.glutenvrij_aanbiedingen.models import Offer
from custom_components.glutenvrij_aanbiedingen.stores.base import StoreError

END = date.today() + timedelta(days=5)
BATCH = [
    [Offer("lidl", "1", "Ciabatta", brand="Schär", price=1.99, old_price=2.99, valid_to=END),
     Offer("lidl", "2", "Pindakaas", price=1.0, old_price=2.0, valid_to=END)],
]


async def fake_fetch(self):
    if self.key == "lidl":
        return list(BATCH[-1])
    raise StoreError("kapot")


async def test_setup_and_new_event(hass: HomeAssistant, hass_ws_client):
    hass.states.async_set("input_text.postcode", "1234AB")
    with patch("custom_components.glutenvrij_aanbiedingen.stores.base.Store.fetch", fake_fetch), \
         patch("custom_components.glutenvrij_aanbiedingen.locator.nearby", return_value={"lidl": [{"naam": "Lidl", "adres": "Straat 1", "afstand_km": 1.2}]}):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert r["type"] is FlowResultType.FORM
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {
            "stores": ["lidl", "ah"], "postcode_entity": "input_text.postcode", "scan_hours": 6,
        })
        assert r["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()

        assert hass.states.get("sensor.glutenvrije_aanbiedingen_total").state == "1"
        lidl = hass.states.get("sensor.glutenvrije_aanbiedingen_lidl")
        assert lidl.state == "1"
        assert lidl.attributes["filialen_dichtbij"][0]["adres"] == "Straat 1"
        ah = hass.states.get("sensor.glutenvrije_aanbiedingen_albert_heijn")
        assert ah.attributes["run_ok"] is False

        events = []
        hass.bus.async_listen(EVENT_NEW, lambda e: events.append(e))
        BATCH.append(BATCH[0] + [Offer("lidl", "3", "Pasta glutenvrij", price=1.5, valid_to=END)])
        await hass.services.async_call("button", "press", {"entity_id": "button.glutenvrije_aanbiedingen_fetch_now"}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get("sensor.glutenvrije_aanbiedingen_total").state == "2"
        assert len(events) == 1 and events[0].data["aantal"] == 1
        assert hass.states.get("sensor.glutenvrije_aanbiedingen_new").state == "1"

        ws = await hass_ws_client(hass)
        await ws.send_json({"id": 1, "type": f"{DOMAIN}/data"})
        msg = await ws.receive_json()
        assert msg["success"] and msg["result"]["total"] == 2
        assert "glutenvrij" in hass.data["frontend_panels"]
