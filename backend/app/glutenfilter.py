from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import yaml

from .models import Offer


def _norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s.lower()).strip()


class GlutenFilter:
    def __init__(self, path: Path):
        self.path = path
        self.reload()

    def reload(self) -> None:
        data = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        self.brands = [_norm(b) for b in data.get("brands", [])]
        self.keywords = [_norm(k) for k in data.get("keywords", [])]
        self.exclude = [_norm(e) for e in data.get("exclude", [])]

    def match(self, offer: Offer) -> str | None:
        text = _norm(" ".join(filter(None, [offer.brand, offer.name, offer.description])))
        if any(e in text for e in self.exclude):
            return None
        if offer.store_label_glutenfree:
            return "label"
        brand = _norm(offer.brand)
        for b in self.brands:
            if (brand and brand.startswith(b)) or re.search(rf"\b{re.escape(b)}\b", text):
                return "merk"
        if any(k in text for k in self.keywords):
            return "trefwoord"
        return None

    def apply(self, offers: list[Offer]) -> list[Offer]:
        out = []
        for o in offers:
            reason = self.match(o)
            if reason:
                o.match_reason = reason
                out.append(o)
        return out
