"""Jumbo via de mobiele API (onofficieel, kan wijzigen)."""
from __future__ import annotations

from ..models import Offer
from .base import Store, parse_date

API = "https://mobileapi.jumbo.com/v17"
HEADERS = {"User-Agent": "Jumbo/10.0 (Android)"}


class Jumbo(Store):
    key, name, osm_brand = "jumbo", "Jumbo", "Jumbo"

    async def search(self, term: str) -> list[Offer]:
        out: list[Offer] = []
        for offset in range(0, 250, 25):
            r = await self.client.get(
                f"{API}/search", params={"q": term, "offset": offset, "limit": 25}, headers=HEADERS
            )
            r.raise_for_status()
            prods = (r.json().get("products") or {}).get("data", [])
            if not prods:
                break
            for p in prods:
                promo = p.get("promotion") or (p.get("promotions") or [None])[0]
                if not promo:
                    continue
                prices = p.get("prices") or {}
                price = (prices.get("promotionalPrice") or prices.get("price") or {}).get("amount")
                old = (prices.get("price") or {}).get("amount")
                img = ((p.get("imageInfo") or {}).get("primaryView") or [{}])[-1].get("url")
                tags = " ".join(str(t) for t in (p.get("badges") or p.get("tags") or []))
                out.append(
                    Offer(
                        store=self.key,
                        product_id=str(p.get("id")),
                        name=p.get("title", ""),
                        brand=p.get("brand"),
                        image=img,
                        url=f"https://www.jumbo.com/producten/{p.get('id')}",
                        price=price / 100 if isinstance(price, (int, float)) else None,
                        old_price=old / 100 if isinstance(old, (int, float)) and old != price else None,
                        promo_text=promo.get("name") or promo.get("summary"),
                        valid_from=parse_date(promo.get("fromDate") or promo.get("startDate")),
                        valid_to=parse_date(promo.get("toDate") or promo.get("endDate")),
                        store_label_glutenfree="gluten" in tags.lower(),
                    )
                )
        return out
