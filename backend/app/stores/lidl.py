"""Lidl NL via de interne zoek-API van lidl.nl. Geen allergenen: merk/trefwoord-match."""
from __future__ import annotations

from ..models import Offer
from .base import BROWSER_UA, Store, parse_date, to_float

API = "https://www.lidl.nl/q/api/search"


class Lidl(Store):
    key, name, osm_brand = "lidl", "Lidl", "Lidl"

    async def search(self, term: str) -> list[Offer]:
        r = await self.client.get(
            API,
            params={"q": term, "locale": "nl_NL", "assortment": "NL", "version": "2.1.0", "fetchsize": 96},
            headers={"User-Agent": BROWSER_UA, "Accept": "application/json"},
        )
        r.raise_for_status()
        out: list[Offer] = []
        for item in r.json().get("items", []):
            d = (item.get("gridbox") or {}).get("data") or {}
            price = d.get("price") or {}
            discount = price.get("discount") or {}
            old = to_float(price.get("oldPrice"))
            if not (old or discount):  # alleen echte aanbiedingen
                continue
            brand = d.get("brand")
            out.append(
                Offer(
                    store=self.key,
                    product_id=str(d.get("erpNumber") or d.get("productId") or item.get("code")),
                    name=d.get("fullTitle") or d.get("title", ""),
                    brand=brand.get("name") if isinstance(brand, dict) else brand,
                    image=d.get("image"),
                    url="https://www.lidl.nl" + d["canonicalUrl"] if d.get("canonicalUrl") else None,
                    price=to_float(price.get("price")),
                    old_price=old,
                    promo_text=discount.get("discountText") or price.get("basePrice", {}).get("text"),
                    valid_from=parse_date((d.get("ribbons") or [{}])[0].get("validFrom") if d.get("ribbons") else d.get("validFrom")),
                    valid_to=parse_date(d.get("validTo") or (d.get("stockAvailability") or {}).get("availabilityEndDate")),
                )
            )
        return out
