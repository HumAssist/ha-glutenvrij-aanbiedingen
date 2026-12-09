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
            r = await self.client.post(
                f"{API}/mobile-auth/v1/auth/token/anonymous", json={"clientId": "appie"}, headers=HEADERS
            )
            r.raise_for_status()
            data = r.json()
            AlbertHeijn._token = data["access_token"]
            AlbertHeijn._token_exp = time.time() + int(data.get("expires_in", 3600)) - 60
        return {**HEADERS, "Authorization": f"Bearer {self._token}"}

    async def search(self, term: str) -> list[Offer]:
        headers = await self._auth()
        out: list[Offer] = []
        for page in range(5):
            r = await self.client.get(
                f"{API}/mobile-services/product/search/v2",
                params={"query": term, "sortOn": "RELEVANCE", "page": page, "size": 100},
                headers=headers,
            )
            r.raise_for_status()
            data = r.json()
            for p in data.get("products", []):
                if not p.get("isBonus"):
                    continue
                props = p.get("properties") or {}
                label = any("gluten" in str(v).lower() for v in props.values()) or GLUTEN_FILTER in str(props)
                imgs = sorted(p.get("images") or [], key=lambda i: i.get("width", 0))
                out.append(
                    Offer(
                        store=self.key,
                        product_id=str(p.get("webshopId")),
                        name=p.get("title", ""),
                        brand=p.get("brand"),
                        description=p.get("descriptionHighlights"),
                        image=imgs[-1]["url"] if imgs else None,
                        url=f"https://www.ah.nl/producten/product/wi{p.get('webshopId')}",
                        price=to_float(p.get("currentPrice")),
                        old_price=to_float(p.get("priceBeforeBonus")),
                        promo_text=p.get("bonusMechanism"),
                        valid_from=parse_date(p.get("bonusStartDate")),
                        valid_to=parse_date(p.get("bonusEndDate")),
                        store_label_glutenfree=label,
                    )
                )
            pages = (data.get("page") or {}).get("totalPages", 1)
            if page + 1 >= pages:
                break
        return out
