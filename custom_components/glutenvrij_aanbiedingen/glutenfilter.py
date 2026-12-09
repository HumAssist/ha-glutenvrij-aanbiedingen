from __future__ import annotations

import re
import unicodedata

from .models import Offer


# "vrij van kleurstof, gluten en lactose", "zonder toegevoegde gluten"
FREE_FROM_RE = re.compile(r"\b(vrij van|zonder)\b[^.]{0,40}\bgluten\b")


def _norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s.lower()).strip()


def parse_list(text: str | list | None) -> list[str]:
    if isinstance(text, list):
        return [t.strip() for t in text if t.strip()]
    return [t.strip() for t in re.split(r"[\n,]", text or "") if t.strip()]


class GlutenFilter:
    def __init__(self, brands: list[str], keywords: list[str], exclude: list[str]):
        self.brands = [_norm(b) for b in brands]
        self.keywords = [_norm(k) for k in keywords]
        self.exclude = [_norm(e) for e in exclude]

    def search_terms(self) -> list[str]:
        return list(dict.fromkeys(self.keywords[:2] + self.brands))

    def match(self, offer: Offer) -> str | None:
        text = _norm(" ".join(filter(None, [offer.brand, offer.name, offer.description])))
        if any(e in text for e in self.exclude):
            return None
        if offer.store_label_glutenfree:
            return "label"
        brand = _norm(offer.brand)
        if offer.extra.get("strict"):
            text = _norm(" ".join(filter(None, [offer.brand, offer.name])))
        for b in self.brands:
            if (brand and brand.startswith(b)) or re.search(rf"\b{re.escape(b)}\b", text):
                return "merk"
        if any(k in text for k in self.keywords) or FREE_FROM_RE.search(text):
            return "trefwoord"
        return None

    def apply(self, offers: list[Offer]) -> list[Offer]:
        out = []
        for o in offers:
            if reason := self.match(o):
                o.match_reason = reason
                out.append(o)
        return out
