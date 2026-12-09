"""Parsers met kleine fixtures (structuur zoals live gezien op 2026-12-09)."""
import html
import json
from unittest.mock import AsyncMock

from custom_components.glutenvrij_aanbiedingen.stores.aldi import Aldi
from custom_components.glutenvrij_aanbiedingen.stores.ekoplaza import Ekoplaza
from custom_components.glutenvrij_aanbiedingen.stores.jumbo import Jumbo
from custom_components.glutenvrij_aanbiedingen.stores.lidl import Lidl


async def test_lidl():
    d = {"category": "Food", "productId": 1, "fullTitle": "CROKY chips", "canonicalUrl": "/p/x",
         "keyfacts": {"description": "<p>Glutenvrij</p>"}, "price": {"price": 1.99},
         "storeStartDate": "2026-12-10", "storeEndDate": "2026-12-13"}
    nf = {"category": "Non Food", "productId": 2, "fullTitle": "Schaar", "price": {"price": 3}}
    page = "".join(f'<div data-grid-data="{html.escape(json.dumps(x))}"></div>' for x in (d, nf))
    s = Lidl(None, [])
    s.get_text = AsyncMock(return_value=page)
    out = await s.fetch()
    assert len(out) == 1 and out[0].valid_to.isoformat() == "2026-12-13" and "Glutenvrij" in out[0].description


async def test_aldi():
    api = [["OFFER_GET", {"res": {"algoliaDataMap": {"x": {"name": "Pasta glutenvrij", "brandName": "X", "sku": "9",
             "currentPrice": {"priceValue": 1.29, "strikePrice": {"strikePriceValue": 1.49},
                              "priceTagLabels": {"promoText1": "-13%"}, "validFrom": "2026-12-08", "validUntil": "2026-12-14"}}}}}]]
    nd = {"props": {"pageProps": {"apiData": json.dumps(api)}}}
    s = Aldi(None, [])
    s.get_text = AsyncMock(return_value=f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(nd)}</script>')
    out = await s.fetch()
    assert out[0].old_price == 1.49 and out[0].promo_text == "-13%"


async def test_ekoplaza():
    data = {"items": [{"product": {"id": 5, "name": "Pizzabodem", "brand": {"name": "Schnitzer"},
             "price": {"inclTax": 2.23}, "originalPrice": {"inclTax": 2.79}, "label": {"name": "20% korting|"},
             "discounts": [{"startDate": "2026-12-09", "endDate": "2026-12-15"}],
             "fields": [{"code": "PFC_CertificationsLabel", "value": "EU-BIO|Glutenvrij"}], "url": "/p/5"}}]}
    s = Ekoplaza(None, ["glutenvrij"])
    s.get_json = AsyncMock(return_value=data)
    out = await s.search("glutenvrij")
    assert out[0].store_label_glutenfree and out[0].promo_text == "20% korting"


async def test_jumbo():
    data = {"data": {"searchProducts": {"count": 2, "products": [
        {"sku": "1", "title": "Croky Chips", "brand": "Croky", "link": "/p/1", "price": {"price": 249, "promoPrice": None},
         "promotions": [{"tags": [{"text": "2 voor 2,99"}], "start": {"date": "2026-12-09"}, "end": {"date": "2026-12-13"}}]},
        {"sku": "2", "title": "Thee", "price": {"price": 199}, "promotions": []}]}}}
    s = Jumbo(None, [])
    Jumbo._version = "x"
    s.post_json = AsyncMock(return_value=data)
    out = await s.search("glutenvrij")
    assert len(out) == 1 and out[0].price == 2.49 and out[0].promo_text == "2 voor 2,99"


async def test_ah_skips_volume_voordeel():
    from custom_components.glutenvrij_aanbiedingen.stores.ah import AlbertHeijn
    data = {"products": [
        {"webshopId": 1, "title": "AH Glutenvrij koekjes", "isBonus": True, "bonusMechanism": "3 voor 3.00",
         "bonusStartDate": "2026-12-07", "bonusEndDate": "2026-12-13", "currentPrice": None, "priceBeforeBonus": 1.49},
        {"webshopId": 2, "title": "Glutenvrij multipack", "isBonus": True, "bonusMechanism": "10% volume voordeel",
         "bonusEndDate": "2999-12-31"}], "page": {"totalPages": 1}}
    s = AlbertHeijn(None, [])
    s._auth = AsyncMock(return_value={})
    s.get_json = AsyncMock(return_value=data)
    out = await s.search("glutenvrij")
    assert [o.product_id for o in out] == ["1"] and out[0].price == 1.49 and out[0].old_price is None


async def test_overpass_fallback():
    from unittest.mock import MagicMock
    from custom_components.glutenvrij_aanbiedingen import locator

    class Resp:
        def __init__(self, body): self.body = body
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        def raise_for_status(self): pass
        async def json(self, content_type=None):
            if isinstance(self.body, Exception):
                raise self.body
            return self.body

    session = MagicMock()
    session.post = MagicMock(side_effect=[Resp(ValueError("html")), Resp({"elements": [1]})])
    assert await locator._overpass(session, "q") == [1]
