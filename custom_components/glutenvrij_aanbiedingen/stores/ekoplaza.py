"""Ekoplaza via de eigen zoek-API (filter op aanbiedingen)."""
from __future__ import annotations

import json

from ..models import Offer
from .base import BROWSER_UA, Store, parse_date, to_float

API = "https://www.ekoplaza.nl/api/search"
PROMO_FILTER = [["ae-combineren-aanbiedingen-nieuw='Aanbieding'"]]


class Ekoplaza(Store):
    key, name, osm_brand = "ekoplaza", "Ekoplaza", "Ekoplaza"

    async def search(self, term: str) -> list[Offer]:
        data = await self.get_json(
            API,
            params={"searchTerm": term, "culture": "nl-NL", "take": 100,
                    "facetFilters": json.dumps(PROMO_FILTER)},
            headers={"User-Agent": BROWSER_UA, "Accept": "application/json"},
        )
        out: list[Offer] = []
        for item in data.get("items", []):
            p = item.get("product") or item
            fields = {f.get("name") or f.get("key"): f.get("value") for f in (p.get("fields") or []) if isinstance(f, dict)}
            certs = str(fields.get("PFC_CertificationsLabel") or "")
            disc = (p.get("discounts") or [{}])[0]
            label = (p.get("label") or {}).get("name") or disc.get("label") or ""
            url = p.get("url")
            img = p.get("image") or (p.get("images") or [None])[0]
            if isinstance(img, dict):
                img = img.get("url") or img.get("src")
            out.append(Offer(
                store=self.key,
                product_id=str(p.get("id") or p.get("sku") or p.get("name")),
                name=p.get("name", ""),
                brand=(p.get("brand") or {}).get("name") if isinstance(p.get("brand"), dict) else p.get("brand"),
                image=img if isinstance(img, str) else None,
                url=("https://www.ekoplaza.nl" + url) if url and url.startswith("/") else url,
                price=to_float((p.get("price") or {}).get("inclTax")),
                old_price=to_float((p.get("originalPrice") or {}).get("inclTax")),
                promo_text=label.strip("| ") or None,
                valid_from=parse_date(disc.get("startDate")),
                valid_to=parse_date(disc.get("endDate")),
                store_label_glutenfree="glutenvrij" in certs.lower(),
            ))
        return out
