from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import date, datetime

import aiohttp

from ..models import Offer

_LOGGER = logging.getLogger(__name__)
BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
TIMEOUT = aiohttp.ClientTimeout(total=30)


class StoreError(Exception):
    """Fout bij ophalen van één winkel."""


def parse_date(v) -> date | None:
    if not v:
        return None
    if isinstance(v, (int, float)):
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
    osm_brand: str = ""
    experimental: bool = False

    def __init__(self, session: aiohttp.ClientSession, search_terms: list[str]):
        self.session = session
        self.search_terms = search_terms

    async def get_json(self, url: str, **kw):
        async with self.session.get(url, timeout=TIMEOUT, **kw) as r:
            r.raise_for_status()
            return await r.json(content_type=None)

    async def get_text(self, url: str, **kw) -> str:
        async with self.session.get(url, timeout=TIMEOUT, **kw) as r:
            r.raise_for_status()
            return await r.text()

    async def post_json(self, url: str, payload: dict, **kw):
        async with self.session.post(url, json=payload, timeout=TIMEOUT, **kw) as r:
            r.raise_for_status()
            return await r.json(content_type=None)

    async def fetch(self) -> list[Offer]:
        seen: dict[str, Offer] = {}
        errors = 0
        for term in self.search_terms:
            try:
                for o in await self.search(term):
                    seen.setdefault(o.product_id, o)
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError) as e:
                errors += 1
                _LOGGER.debug("%s: zoeken op %r faalde: %s", self.key, term, e)
                last = e
            await asyncio.sleep(0.5)
        if errors == len(self.search_terms):
            raise StoreError(f"alle zoekopdrachten faalden ({type(last).__name__}: {last})")
        return list(seen.values())

    async def search(self, term: str) -> list[Offer]:
        raise NotImplementedError


def embedded_json_blobs(html: str) -> list:
    blobs = []
    for m in re.finditer(r'<script[^>]*type="application/(?:ld\+)?json"[^>]*>(.*?)</script>', html, re.S):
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
        out.append(Offer(
            store=store,
            product_id=str(d.get("sku") or d.get("gtin13") or d.get("url") or d["name"]),
            name=d["name"], brand=brand, description=d.get("description"),
            image=img if isinstance(img, str) else None,
            url=d.get("url") or offers.get("url"),
            price=to_float(offers.get("price")),
            valid_to=parse_date(offers.get("priceValidUntil")),
        ))
    return out
