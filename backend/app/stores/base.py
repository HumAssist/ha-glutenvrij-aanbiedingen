from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime

import httpx

from ..models import Offer

log = logging.getLogger(__name__)
BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def parse_date(v) -> date | None:
    if not v:
        return None
    if isinstance(v, (int, float)):  # epoch (ms of s)
        v = v / 1000 if v > 1e11 else v
        return datetime.fromtimestamp(v).date()
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).date()
    except ValueError:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(v))
        return date(*map(int, m.groups())) if m else None


def to_float(v) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d,.\-]", "", str(v)).replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


class Store:
    key: str = ""
    name: str = ""
    osm_brand: str = ""        # brand-naam in OpenStreetMap, voor filialen
    experimental: bool = False

    def __init__(self, client: httpx.AsyncClient, search_terms: list[str]):
        self.client = client
        self.search_terms = search_terms

    async def fetch(self) -> list[Offer]:
        """Haal aanbiedingen op die kandidaat zijn (filter gebeurt centraal)."""
        seen: dict[str, Offer] = {}
        for term in self.search_terms:
            try:
                for o in await self.search(term):
                    seen.setdefault(o.product_id, o)
            except httpx.HTTPError as e:
                log.warning("%s: zoeken op %r faalde: %s", self.key, term, e)
        return list(seen.values())

    async def search(self, term: str) -> list[Offer]:
        raise NotImplementedError


# --- Generieke helpers voor sites zonder bekende API -------------------------

def embedded_json_blobs(html: str) -> list:
    """__NEXT_DATA__, __NUXT__, JSON-LD en andere <script type=application/json>."""
    blobs = []
    for m in re.finditer(
        r'<script[^>]*type="application/(?:ld\+)?json"[^>]*>(.*?)</script>', html, re.S
    ):
        try:
            blobs.append(json.loads(m.group(1)))
        except json.JSONDecodeError:
            pass
    return blobs


def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def offers_from_jsonld(store: str, blobs: list) -> list[Offer]:
    """Pak schema.org Product-objecten met een (actie)prijs."""
    out = []
    for d in (x for b in blobs for x in walk(b)):
        if d.get("@type") != "Product" or not d.get("name"):
            continue
        offers = d.get("offers") or {}
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        brand = d.get("brand")
        if isinstance(brand, dict):
            brand = brand.get("name")
        img = d.get("image")
        if isinstance(img, list):
            img = img[0] if img else None
        out.append(
            Offer(
                store=store,
                product_id=str(d.get("sku") or d.get("gtin13") or d.get("url") or d["name"]),
                name=d["name"],
                brand=brand,
                description=d.get("description"),
                image=img if isinstance(img, str) else None,
                url=d.get("url") or offers.get("url"),
                price=to_float(offers.get("price")),
                valid_to=parse_date(offers.get("priceValidUntil")),
                extra={"jsonld": True},
            )
        )
    return out
