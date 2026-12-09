from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from . import locator
from .const import (
    CONF_BRANDS, CONF_EXCLUDE, CONF_KEYWORDS, CONF_POSTCODE, CONF_POSTCODE_ENTITY, CONF_RADIUS, CONF_RADIUS_ENTITY,
    CONF_SCAN_HOURS, CONF_STORES, DEFAULT_BRANDS, DEFAULT_EXCLUDE, DEFAULT_KEYWORDS,
    DEFAULT_RADIUS_KM, DEFAULT_SCAN_HOURS, DOMAIN, EVENT_NEW, PANEL_URL, STORE_NAMES,
)
from .glutenfilter import GlutenFilter, parse_list
from .stores import ALL_STORES

_LOGGER = logging.getLogger(__name__)
KEEP_DAYS = 30
NEARBY_TTL = timedelta(days=7)


class GlutenvrijCoordinator(DataUpdateCoordinator[dict]):
    """Haalt aanbiedingen op, filtert op glutenvrij en bewaart ze in HA-opslag."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.opts = {**entry.data, **entry.options}
        super().__init__(
            hass, _LOGGER, name=DOMAIN,
            update_interval=timedelta(hours=self.opts.get(CONF_SCAN_HOURS, DEFAULT_SCAN_HOURS)),
        )
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.offers: dict[str, dict] = {}   # key -> offer dict (+ first_seen/last_seen)
        self.runs: dict[str, dict] = {}
        self.new_keys: set[str] = set()
        self.last_run: str | None = None
        self._nearby_cache: dict = {}  # "postcode|straal|winkels" -> {"ts": iso, "data": {...}}
        self.nearby_error: str | None = None
        self._nearby_pending: set[str] = set()
        self.refreshing = False
        self._session = None
        self._postcode: str | None = self.opts.get(CONF_POSTCODE) or None
        self._radius: float = float(self.opts.get(CONF_RADIUS, DEFAULT_RADIUS_KM))

    # ---------- instellingen ----------
    @property
    def store_keys(self) -> list[str]:
        return [s for s in self.opts.get(CONF_STORES, list(ALL_STORES)) if s in ALL_STORES]

    def _helper(self, key: str) -> str | None:
        ent = self.opts.get(key)
        st = self.hass.states.get(ent) if ent else None
        if st and st.state not in ("unknown", "unavailable", ""):
            return st.state
        return None

    @property
    def postcode(self) -> str | None:
        """Eigen entiteit; een (oude) externe helper wint als die is ingesteld."""
        return self._helper(CONF_POSTCODE_ENTITY) or self._postcode

    @property
    def radius(self) -> float:
        try:
            return float(self._helper(CONF_RADIUS_ENTITY) or self._radius)
        except ValueError:
            return self._radius

    async def async_set_location(self, postcode: str | None = None, radius: float | None = None) -> None:
        if postcode is not None:
            self._postcode = postcode.strip().upper().replace(" ", "") or None
        if radius is not None:
            self._radius = float(radius)
        await self.async_rebuild()

    def _filter(self) -> GlutenFilter:
        return GlutenFilter(
            parse_list(self.opts.get(CONF_BRANDS, DEFAULT_BRANDS)),
            parse_list(self.opts.get(CONF_KEYWORDS, DEFAULT_KEYWORDS)),
            parse_list(self.opts.get(CONF_EXCLUDE, DEFAULT_EXCLUDE)),
        )

    # ---------- opslag ----------
    async def async_load(self) -> None:
        saved = await self.store.async_load() or {}
        self.offers = saved.get("offers", {})
        self.runs = saved.get("runs", {})
        self._nearby_cache = saved.get("nearby", {})
        self.last_run = saved.get("last_run")
        self.data = await self._build()

    async def _save(self) -> None:
        await self.store.async_save({"offers": self.offers, "runs": self.runs, "last_run": self.last_run,
                                     "nearby": self._nearby_cache})

    # ---------- ophalen ----------
    async def _async_update_data(self) -> dict:
        self.refreshing = True
        try:
            return await self._scrape()
        finally:
            self.refreshing = False

    async def _scrape(self) -> dict:
        if self._session is None:
            # lidl.nl stuurt een header > 8 KB (CSP); standaard-aiohttp weigert dat
            self._session = async_create_clientsession(self.hass, max_field_size=65536, max_line_size=65536)
        session = self._session
        gf = self._filter()
        terms = gf.search_terms()
        now = datetime.now().isoformat(timespec="seconds")
        new_keys: set[str] = set()
        first_run = not self.offers and not self.runs

        for key in self.store_keys:
            cls = ALL_STORES[key]
            try:
                matched = gf.apply(await cls(session, terms).fetch())
            except Exception as err:  # één kapotte winkel mag de rest niet stoppen
                _LOGGER.warning("%s: ophalen mislukt: %s", cls.name, err)
                self.runs[key] = {"last_run": now, "ok": False, "count": 0, "error": str(err)[:300]}
                continue
            # aanbiedingen van deze winkel die niet meer gevonden worden, vervallen direct
            current_keys = {o.key for o in matched}
            self.offers = {k: v for k, v in self.offers.items() if v["store"] != key or k in current_keys}
            for o in matched:
                d = o.to_dict()
                prev = self.offers.get(d["key"])
                d["first_seen"] = prev["first_seen"] if prev else now
                d["last_seen"] = now
                if not prev:
                    new_keys.add(d["key"])
                self.offers[d["key"]] = d
            self.runs[key] = {"last_run": now, "ok": True, "count": len(matched), "error": None}
            _LOGGER.debug("%s: %d glutenvrije aanbiedingen", cls.name, len(matched))

        cutoff = (datetime.now() - timedelta(days=KEEP_DAYS)).isoformat()
        self.offers = {k: v for k, v in self.offers.items() if v["last_seen"] >= cutoff}
        self.last_run = now
        self.new_keys = new_keys
        await self._save()
        data = await self._build()

        if new_keys and not first_run:
            new = [o for o in data["offers"] if o["key"] in new_keys]
            self.hass.bus.async_fire(EVENT_NEW, {
                "aantal": len(new),
                "winkels": sorted({o["store"] for o in new}),
                "producten": [f'{o["name"]} ({STORE_NAMES.get(o["store"], o["store"])})' for o in new[:15]],
                "folder_url": f"/{PANEL_URL}",
            })
        return data

    async def _get_nearby(self) -> dict:
        """Geeft gecachte filialen direct terug; ophalen gebeurt op de achtergrond (kan ~1 min duren)."""
        pc = self.postcode
        if not pc:
            return {}
        key = f"{pc.replace(' ', '').upper()}|{self.radius:g}|{','.join(self.store_keys)}"
        hit = self._nearby_cache.get(key)
        fresh = hit and datetime.now() - datetime.fromisoformat(hit["ts"]) < NEARBY_TTL
        if not fresh and key not in self._nearby_pending:
            self._nearby_pending.add(key)
            self.entry.async_create_background_task(
                self.hass, self._fetch_nearby(key, pc, self.radius), f"{DOMAIN}_filialen"
            )
        return hit["data"] if hit else {}

    async def _fetch_nearby(self, key: str, pc: str, radius: float) -> None:
        try:
            data = await locator.nearby(
                async_get_clientsession(self.hass), pc, radius,
                {k: ALL_STORES[k].osm_brand for k in self.store_keys},
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Filialen zoeken mislukt: %s", err)
            self.nearby_error = str(err)[:300]
        else:
            self.nearby_error = None
            self._nearby_cache = {key: {"ts": datetime.now().isoformat(), "data": data}}
            await self._save()
        finally:
            self._nearby_pending.discard(key)
        await self.async_rebuild()

    async def _build(self) -> dict:
        today = date.today().isoformat()
        stale = (datetime.now() - timedelta(hours=36)).isoformat()
        offers = [
            {**o, "is_new": o["key"] in self.new_keys}
            for o in self.offers.values()
            if (o.get("valid_to") and o["valid_to"] >= today) or (not o.get("valid_to") and o["last_seen"] >= stale)
        ]
        offers.sort(key=lambda o: (o["store"], -(o.get("discount_pct") or 0), o["name"]))
        near = await self._get_nearby()
        stores = {
            k: {
                "name": ALL_STORES[k].name,
                "experimental": ALL_STORES[k].experimental,
                "count": sum(o["store"] == k for o in offers),
                "nearby": near.get(k, [])[:3],
                "run": self.runs.get(k),
            }
            for k in self.store_keys
        }
        return {
            "updated": self.last_run, "postcode": self.postcode, "radius_km": self.radius,
            "total": len(offers), "new_count": sum(o["is_new"] for o in offers),
            "nearby_error": self.nearby_error,
            "nearby_loading": bool(self._nearby_pending),
            "stores": stores, "offers": offers,
        }

    async def async_rebuild(self) -> None:
        """Opnieuw opbouwen zonder te scrapen (bv. na wijziging postcode-helper)."""
        self.data = await self._build()
        self.async_update_listeners()
