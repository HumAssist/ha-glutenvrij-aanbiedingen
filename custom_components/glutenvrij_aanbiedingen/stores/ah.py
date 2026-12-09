"""Albert Heijn via de (onofficiële) app-API.

Bron endpoints: https://gist.github.com/jabbink/8bfa44bdfc535d696b340c46d228fdd1
"""
from __future__ import annotations

import time

from ..models import Offer
from .base import Store, parse_date, to_float

API = "https://api.ah.nl"
HEADERS = {"User-Agent": "Appie/8.22.3", "Content-Type": "application/json", "x-application": "AHWEBSHOP"}
GLUTEN_FILTER = "sp_include_intolerance_geen_gluten"


class AlbertHeijn(Store):
    key, name, osm_brand = "ah", "Albert Heijn", "Albert Heijn"
    _token: str | None = None
    _token_exp: float = 0

    async def _auth(self) -> dict:
        if not self._token or time.time() > self._token_exp:
            async with self.session.post(
                f"{API}/mobile-auth/v1/auth/token/anonymous", json={"clientId": "appie"}, headers=HEADERS
            ) as r:
                r.raise_for_status()
                data = await r.json(content_type=None)
            AlbertHeijn._token = data["access_token"]
            AlbertHeijn._token_exp = time.time() + int(data.get("expires_in", 3600)) - 60
        return {**HEADERS, "Authorization": f"Bearer {self._token}"}

    async def search(self, term: str) -> list[Offer]:
        headers = await self._auth()
        out: list[Offer] = []
        for page in range(5):
            data = await self.get_json(
                f"{API}/mobile-services/product/search/v2",
                params={"query": term, "sortOn": "RELEVANCE", "page": page, "size": 100},
                headers=headers,
            )
            for p in data.get("products", []):
                mech = (p.get("bonusMechanism") or "").lower()
                if (not p.get("isBonus") or "volume voordeel" in mech
                        or str(p.get("bonusEndDate", "")).startswith("2999")):
                    continue  # permanente multipack-'voordelen' zijn geen echte bonus
                current = to_float(p.get("currentPrice"))
                # Zoeken op "glutenvrij" geeft ook komkommers e.d.: alleen titel+merk telt (strenge match)
                imgs = sorted(p.get("images") or [], key=lambda i: i.get("width", 0))
                out.append(
                    Offer(
                        store=self.key,
                        product_id=str(p.get("webshopId")),
                        name=p.get("title", ""),
                        brand=p.get("brand"),
                        image=imgs[-1]["url"] if imgs else None,
                        url=f"https://www.ah.nl/producten/product/wi{p.get('webshopId')}",
                        # bij x-voor-y-acties is currentPrice leeg: toon normale prijs + mechanisme
                        price=current or to_float(p.get("priceBeforeBonus")),
                        old_price=to_float(p.get("priceBeforeBonus")) if current else None,
                        promo_text=p.get("bonusMechanism") or next(
                            (d.get("defaultDescription") for d in p.get("discountLabels") or [] if d.get("defaultDescription")), None),
                        extra={"strict": True},
                        valid_from=parse_date(p.get("bonusStartDate")),
                        valid_to=parse_date(p.get("bonusEndDate")),
                    )
                )
            pages = (data.get("page") or {}).get("totalPages", 1)
            if page + 1 >= pages:
                break
        return out
