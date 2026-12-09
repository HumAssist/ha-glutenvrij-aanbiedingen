"""PLUS: nog niet ondersteund (OutSystems-API vereist een CSRF-token)."""
from __future__ import annotations

from ..models import Offer
from .base import Store, StoreError


class Plus(Store):
    key, name, osm_brand = "plus", "PLUS", "PLUS"
    experimental = True

    async def fetch(self) -> list[Offer]:
        raise StoreError("PLUS wordt nog niet ondersteund")
