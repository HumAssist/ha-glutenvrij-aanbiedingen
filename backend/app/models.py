from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date


@dataclass
class Offer:
    store: str                      # ah, jumbo, lidl, aldi, plus, ekoplaza
    product_id: str
    name: str
    brand: str | None = None
    description: str | None = None
    image: str | None = None
    url: str | None = None
    price: float | None = None      # actieprijs
    old_price: float | None = None  # van-prijs
    promo_text: str | None = None   # "2e halve prijs", "1+1 gratis"
    valid_from: date | None = None
    valid_to: date | None = None
    store_label_glutenfree: bool = False  # winkel zegt zelf glutenvrij
    match_reason: str | None = None       # label / merk / trefwoord
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.store}:{self.product_id}:{self.valid_from or ''}"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["key"] = self.key
        d["valid_from"] = self.valid_from.isoformat() if self.valid_from else None
        d["valid_to"] = self.valid_to.isoformat() if self.valid_to else None
        if self.price and self.old_price and self.old_price > self.price:
            d["discount_pct"] = round(100 * (1 - self.price / self.old_price))
        else:
            d["discount_pct"] = None
        return d
