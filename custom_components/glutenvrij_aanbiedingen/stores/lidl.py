"""Lidl NL: leest de aanbiedingenpagina (productdata staat als JSON in data-grid-data)."""
from __future__ import annotations

import html as htmllib
import json
import re

from ..models import Offer
from .base import BROWSER_UA, Store, parse_date, to_float

BASE = "https://www.lidl.nl"
OFFERS_URL = f"{BASE}/c/aanbiedingen/a10008785"
MAX_SUBPAGES = 12


def _grid_items(page: str) -> list[dict]:
    items = []
    for m in re.finditer(r'data-grid-data="([^"]+)"', page):
        try:
            d = json.loads(htmllib.unescape(m.group(1)))
        except json.JSONDecodeError:
            continue
        items.extend(d if isinstance(d, list) else [d])
    return items


def _validity(d: dict):
    price = d.get("price") or {}
    start = d.get("storeStartDate") or price.get("startDate")
    end = d.get("storeEndDate") or price.get("endDate")
    for b in ((d.get("stockAvailability") or {}).get("badgeInfoV2") or []):
        start = start or b.get("validFrom")
        end = end or b.get("validUntil")
    return parse_date(start), parse_date(end)


class Lidl(Store):
    key, name, osm_brand = "lidl", "Lidl", "Lidl"

    async def fetch(self) -> list[Offer]:
        headers = {"User-Agent": BROWSER_UA}
        page = await self.get_text(OFFERS_URL, headers=headers)
        items = _grid_items(page)
        subs = list(dict.fromkeys(re.findall(r'href="(/c/[^"#?]+/a1\d{7})"', page)))[:MAX_SUBPAGES]
        for sub in subs:
            try:
                items += _grid_items(await self.get_text(BASE + sub, headers=headers))
            except Exception:  # noqa: BLE001 - subpagina optioneel
                continue
        out: dict[str, Offer] = {}
        for d in items:
            if d.get("category") and d.get("category") != "Food":
                continue
            pid = str(d.get("productId") or d.get("erpNumber") or d.get("fullTitle"))
            if pid in out:
                continue
            price = d.get("price") or {}
            disc = price.get("discount") or {}
            vf, vt = _validity(d)
            brand = d.get("brand")
            badges = [b.get("text") for b in ((d.get("stockAvailability") or {}).get("badgeInfo") or {}).get("badges", []) if b.get("text")]
            out[pid] = Offer(
                store=self.key,
                product_id=pid,
                name=d.get("fullTitle") or d.get("title", ""),
                brand=brand.get("name") if isinstance(brand, dict) else brand,
                description=" ".join(filter(None, [
                    re.sub(r"<[^>]+>", " ", (d.get("keyfacts") or {}).get("description") or ""),
                    # glutenvrij-info staat vaak alleen in de alt-tekst van de foto's
                    *[i.get("accessibility") for i in d.get("imageList_V1") or [] if isinstance(i, dict)],
                ])),
                image=d.get("image"),
                url=BASE + d["canonicalUrl"] if d.get("canonicalUrl") else None,
                price=to_float(price.get("price")),
                old_price=to_float(price.get("oldPrice") or disc.get("deletedPrice")),
                promo_text=disc.get("discountText") or (badges[0] if badges else None),
                valid_from=vf,
                valid_to=vt,
            )
        return list(out.values())
