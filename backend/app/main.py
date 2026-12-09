from __future__ import annotations

import asyncio
import logging
import os
import shutil
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from . import locator
from .db import DB
from .glutenfilter import GlutenFilter
from .stores import ALL_STORES

logging.basicConfig(level=os.getenv("GV_LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("glutenvrij")

DATA = Path(os.getenv("GV_DATA_DIR", "./data"))
CONF = Path(os.getenv("GV_CONFIG_DIR", "./config"))
SCHEDULE = os.getenv("GV_SCHEDULE", "0 7 * * *")  # dagelijks 07:00
STORES = [s.strip() for s in os.getenv("GV_STORES", ",".join(ALL_STORES)).split(",") if s.strip()]
DEFAULT_POSTCODE = os.getenv("GV_POSTCODE", "")
DEFAULT_RADIUS = float(os.getenv("GV_RADIUS_KM", "10"))
API_TOKEN = os.getenv("GV_API_TOKEN", "")  # optioneel, beschermt /api/refresh

CONF.mkdir(parents=True, exist_ok=True)
brands_file = CONF / "brands.yaml"
if not brands_file.exists():
    default = Path(__file__).parent.parent / "default-config" / "brands.yaml"
    if not default.exists():
        default = Path(__file__).parent.parent / "config" / "brands.yaml"
    shutil.copy(default, brands_file)

db = DB(DATA / "glutenvrij.db")
gfilter = GlutenFilter(brands_file)
state = {"running": False, "last_run": None, "new_keys": []}
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def search_terms() -> list[str]:
    return list(dict.fromkeys(gfilter.keywords[:2] + gfilter.brands))


async def run_scrape() -> dict:
    if state["running"]:
        return {"status": "already_running"}
    state["running"] = True
    gfilter.reload()
    new_keys: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            for key in STORES:
                cls = ALL_STORES.get(key)
                if not cls:
                    continue
                try:
                    raw = await cls(client, search_terms()).fetch()
                    matched = gfilter.apply(raw)
                    new_keys += db.upsert([o.to_dict() for o in matched])
                    db.log_run(key, True, len(matched), None)
                    log.info("%s: %d kandidaten, %d glutenvrij in aanbieding", key, len(raw), len(matched))
                except Exception as e:  # één kapotte winkel mag de rest niet stoppen
                    log.exception("%s faalde", key)
                    db.log_run(key, False, 0, f"{type(e).__name__}: {e}"[:300])
                await asyncio.sleep(2)
        db.cleanup()
        state["new_keys"] = new_keys
        state["last_run"] = datetime.now().isoformat(timespec="seconds")
        return {"status": "ok", "new": len(new_keys)}
    finally:
        state["running"] = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    sched = AsyncIOScheduler()
    sched.add_job(run_scrape, CronTrigger.from_crontab(SCHEDULE), id="scrape")
    sched.start()
    if not db.runs():
        asyncio.create_task(run_scrape())  # eerste start: meteen vullen
    yield
    sched.shutdown()


app = FastAPI(title="Glutenvrije aanbiedingen", lifespan=lifespan)


async def build(postcode: str, radius: float) -> dict:
    offers = db.current()
    offers.sort(key=lambda o: (o["store"], -(o.get("discount_pct") or 0), o["name"]))
    near: dict = {}
    if postcode:
        try:
            async with httpx.AsyncClient(timeout=40) as c:
                near = await locator.nearby(c, postcode, radius, {k: ALL_STORES[k].osm_brand for k in STORES if k in ALL_STORES})
        except Exception as e:
            log.warning("filialen zoeken faalde: %s", e)
    runs = db.runs()
    stores = {}
    for key in STORES:
        cls = ALL_STORES.get(key)
        if not cls:
            continue
        items = [o for o in offers if o["store"] == key]
        stores[key] = {
            "name": cls.name,
            "experimental": cls.experimental,
            "count": len(items),
            "nearby": near.get(key, [])[:3],
            "run": runs.get(key),
        }
    new = set(state["new_keys"])
    for o in offers:
        o["is_new"] = o["key"] in new
    return {
        "updated": state["last_run"],
        "postcode": postcode,
        "radius_km": radius,
        "total": len(offers),
        "new_count": sum(o["is_new"] for o in offers),
        "stores": stores,
        "offers": offers,
    }


@app.get("/api/offers")
async def api_offers(postcode: str = Query(DEFAULT_POSTCODE), radius: float = Query(DEFAULT_RADIUS)):
    return await build(postcode, radius)


@app.get("/api/status")
async def api_status():
    return {"running": state["running"], "last_run": state["last_run"], "stores": db.runs(), "schedule": SCHEDULE}


@app.post("/api/refresh")
async def api_refresh(authorization: str | None = Header(None)):
    if API_TOKEN and authorization != f"Bearer {API_TOKEN}":
        raise HTTPException(401)
    asyncio.create_task(run_scrape())
    return {"status": "started"}


@app.get("/", response_class=HTMLResponse)
async def folder(request: Request, postcode: str = Query(DEFAULT_POSTCODE), radius: float = Query(DEFAULT_RADIUS),
                 winkel: str | None = None):
    data = await build(postcode, radius)
    if winkel:
        data["offers"] = [o for o in data["offers"] if o["store"] == winkel]
    return templates.TemplateResponse(request, "folder.html", {"d": data, "today": date.today().isoformat(), "winkel": winkel})
