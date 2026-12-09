"""Filialen in de buurt: postcode → coördinaten (PDOK) → supermarkten (OpenStreetMap/Overpass)."""
from __future__ import annotations

import math

import aiohttp

PDOK = "https://api.pdok.nl/bzk/locatieserver/search/v3_1/free"
OVERPASS = "https://overpass-api.de/api/interpreter"
UA = "ha-glutenvrij-aanbiedingen/0.2"


def _dist(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


async def geocode(session: aiohttp.ClientSession, postcode: str) -> tuple[float, float] | None:
    async with session.get(PDOK, params={"q": postcode, "rows": 1, "fl": "centroide_ll"},
                           headers={"User-Agent": UA}, timeout=aiohttp.ClientTimeout(total=15)) as r:
        r.raise_for_status()
        docs = (await r.json(content_type=None)).get("response", {}).get("docs", [])
    if not docs:
        return None
    lon, lat = map(float, docs[0]["centroide_ll"].removeprefix("POINT(").rstrip(")").split())
    return lat, lon


async def nearby(session: aiohttp.ClientSession, postcode: str, radius_km: float,
                 brands: dict[str, str]) -> dict[str, list]:
    loc = await geocode(session, postcode)
    if not loc:
        return {}
    lat, lon = loc
    brand_re = "|".join(brands.values())
    q = (f'[out:json][timeout:25];nwr["shop"~"supermarket|health_food|convenience"]'
         f'["brand"~"^({brand_re})$",i](around:{int(radius_km * 1000)},{lat},{lon});out center tags;')
    async with session.post(OVERPASS, data={"data": q}, headers={"User-Agent": UA},
                            timeout=aiohttp.ClientTimeout(total=40)) as r:
        r.raise_for_status()
        elements = (await r.json(content_type=None)).get("elements", [])
    result: dict[str, list] = {k: [] for k in brands}
    for el in elements:
        t = el.get("tags", {})
        elat = el.get("lat") or el.get("center", {}).get("lat")
        elon = el.get("lon") or el.get("center", {}).get("lon")
        if elat is None:
            continue
        for key, brand in brands.items():
            if t.get("brand", "").lower() == brand.lower():
                addr = " ".join(filter(None, [t.get("addr:street"), t.get("addr:housenumber")]))
                result[key].append({
                    "naam": t.get("name", brand),
                    "adres": ", ".join(filter(None, [addr, t.get("addr:city")])),
                    "afstand_km": round(_dist(lat, lon, elat, elon), 1),
                    "lat": elat, "lon": elon,
                })
    for v in result.values():
        v.sort(key=lambda s: s["afstand_km"])
    return result
