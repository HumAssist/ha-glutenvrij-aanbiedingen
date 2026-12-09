"""Ekoplaza (EXPERIMENTEEL): leest de zoekpagina en de ingebedde JSON (JSON-LD / app-state).

Het definitieve endpoint wordt bepaald tijdens de live test op het homelab;
tot die tijd levert dit wat de pagina zelf als productdata meegeeft.
"""
from __future__ import annotations

from urllib.parse import quote

from ..models import Offer
from .base import BROWSER_UA, Store, embedded_json_blobs, offers_from_jsonld

SEARCH_URL = "https://www.ekoplaza.nl/nl/zoeken?q={q}"


class Ekoplaza(Store):
    key, name, osm_brand = "ekoplaza", "Ekoplaza", "Ekoplaza"
    experimental = True

    async def search(self, term: str) -> list[Offer]:
        html = await self.get_text(
            SEARCH_URL.format(q=quote(term)), headers={"User-Agent": BROWSER_UA}, allow_redirects=True
        )
        offers = offers_from_jsonld(self.key, embedded_json_blobs(html))
        # Zonder oude prijs of geldigheid weten we niet zeker of het een actie is.
        return [o for o in offers if o.old_price or o.valid_to or o.promo_text]
