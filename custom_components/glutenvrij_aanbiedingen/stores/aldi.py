"""Aldi NL: leest de aanbiedingenpagina (__NEXT_DATA__ → apiData → OFFER_GET)."""
from __future__ import annotations

import json
import re

from ..models import Offer
from .base import BROWSER_UA, Store, parse_date, to_float, walk

BASE = "https://www.aldi.nl"
OFFERS_URL = f"{BASE}/aanbiedingen.html"


class Aldi(Store):
    key, name, osm_brand = "aldi", "Aldi", "Aldi"

    async def fetch(self) -> list[Offer]:
        page = await self.get_text(OFFERS_URL, headers={"User-Agent": BROWSER_UA})
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
        if not m:
            raise ValueError("__NEXT_DATA__ niet gevonden")
        nd = json.loads(m.group(1))
        api = (nd.get("props") or {}).get("pageProps", {}).get("apiData")
        if isinstance(api, str):
            api = json.loads(api)
        out: dict[str, Offer] = {}
        for d in walk(api):
            cp = d.get("currentPrice")
            if not (isinstance(cp, dict) and d.get("name")):
                continue
            pid = str(d.get("sku") or d.get("productId") or d.get("objectID") or d.get("productSlug") or d["name"])
            if pid in out:
                continue
            strike = (cp.get("strikePrice") or {}).get("strikePriceValue")
            labels = cp.get("priceTagLabels") or {}
            promo = (d.get("promotionPrices") or [{}])[0]
            img = next((a.get("url") for a in d.get("assets") or [] if a.get("type") != "seal" and a.get("url")), None)
            slug = d.get("productSlug")
            out[pid] = Offer(
                store=self.key,
                product_id=pid,
                name=d["name"],
                brand=d.get("brandName"),
                description=d.get("shortDescription") or d.get("description"),
                image=img.replace("{width}", "400").replace("{slug}", slug or "") if img else None,
                url=f"{BASE}/product/{slug}.html" if slug else None,
                price=to_float(cp.get("priceValue")),
                old_price=to_float(strike),
                promo_text=labels.get("promoText1") or labels.get("promoText2"),
                valid_from=parse_date(cp.get("validFrom") or promo.get("validFromLocalDate")),
                valid_to=parse_date(cp.get("validUntil") or promo.get("validUntilLocalDate")),
            )
        return list(out.values())
