"""Jumbo via de GraphQL-API van jumbo.com."""
from __future__ import annotations

import re

from ..models import Offer
from .base import BROWSER_UA, Store, parse_date

GRAPHQL = "https://www.jumbo.com/api/graphql"
FALLBACK_VERSION = "master-v40.21.0-web"
QUERY = """query SearchProducts($input: ProductSearchInput!) {
  searchProducts(input: $input) {
    count
    products {
      sku title brand link image
      price { price promoPrice }
      promotions { id tags { text } start { date } end { date } durationTexts { shortTitle } }
    }
  }
}"""


class Jumbo(Store):
    key, name, osm_brand = "jumbo", "Jumbo", "Jumbo"
    _version: str | None = None

    async def _headers(self) -> dict:
        if not Jumbo._version:
            try:
                html = await self.get_text("https://www.jumbo.com/", headers={"User-Agent": BROWSER_UA})
                m = re.search(r"master-v[\d.]+-web", html)
                Jumbo._version = m.group(0) if m else FALLBACK_VERSION
            except Exception:  # noqa: BLE001
                Jumbo._version = FALLBACK_VERSION
        return {
            "User-Agent": BROWSER_UA,
            "Content-Type": "application/json",
            "apollographql-client-name": "JUMBO_WEB-search",
            "apollographql-client-version": Jumbo._version,
            "x-source": "JUMBO_WEB-search",
        }

    async def search(self, term: str) -> list[Offer]:
        headers = await self._headers()
        out: list[Offer] = []
        for offset in range(0, 240, 24):
            data = await self.post_json(GRAPHQL, {
                "operationName": "SearchProducts",
                "query": QUERY,
                "variables": {"input": {"searchType": "keyword", "searchTerms": term, "offSet": offset, "limit": 24}},
            }, headers=headers)
            if data.get("errors") and not data.get("data"):
                raise ValueError(data["errors"][0].get("message"))
            res = (data.get("data") or {}).get("searchProducts") or {}
            prods = res.get("products") or []
            for p in prods:
                promos = p.get("promotions") or []
                if not promos:
                    continue
                pr = promos[0]
                price = p.get("price") or {}
                promo_price, base = price.get("promoPrice"), price.get("price")
                tags = " ".join(t.get("text", "") for t in pr.get("tags") or [])
                link = p.get("link") or ""
                out.append(Offer(
                    store=self.key,
                    product_id=str(p.get("sku")),
                    name=p.get("title", ""),
                    brand=p.get("brand"),
                    image=p.get("image"),
                    url=("https://www.jumbo.com" + link) if link.startswith("/") else link or None,
                    price=(promo_price or base) / 100 if (promo_price or base) else None,
                    old_price=base / 100 if promo_price and base and base > promo_price else None,
                    promo_text=tags or (pr.get("durationTexts") or {}).get("shortTitle"),
                    valid_from=parse_date((pr.get("start") or {}).get("date")),
                    valid_to=parse_date((pr.get("end") or {}).get("date")),
                ))
            if offset + 24 >= (res.get("count") or 0) or not prods:
                break
        return out
