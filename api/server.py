"""HTTP API for the website, plus the built site itself when web/dist exists.

Run:  python api/server.py            (http://localhost:8600)
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import sys
import threading
import time
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so a host can import this file from any folder

from starlette.applications import Starlette  # noqa: E402
from starlette.concurrency import run_in_threadpool  # noqa: E402
from starlette.middleware import Middleware  # noqa: E402
from starlette.middleware.gzip import GZipMiddleware  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse  # noqa: E402
from starlette.routing import Mount, Route  # noqa: E402
from starlette.staticfiles import StaticFiles  # noqa: E402

from pages import fno, headlines, home, market, odds, session, stock, trade  # noqa: E402
from pages.common import BadRequest, NotFound, market_open, now_ist  # noqa: E402
from lib.risk import DEFAULT_RATES  # noqa: E402
from lib.universe import INDICES, LARGE_CAPS, normalize_symbol  # noqa: E402

DIST = Path(__file__).resolve().parents[1] / "web" / "dist"
SITE_PAGES = ("market", "scanner", "stock", "probability", "news", "risk", "intraday", "options", "about")
SYMBOL = re.compile(r"[A-Z0-9&^._-]{1,24}")
FRESH = 300  # seconds
KEEP = 200  # answers
MAX_BODY = 2_000_000  # bytes, enough for the largest option-chain CSV
log = logging.getLogger("stocklab")

_cache: dict[str, tuple[float, dict]] = {}
_guard = threading.Lock()
_locks = [threading.Lock() for _ in range(64)]  # shared by hash, so visitors cannot grow the list


def cached(key: str, build) -> dict:
    """Serve a fresh copy, or the last good one while a single caller rebuilds it."""
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < FRESH:
        return hit[1]
    lock = _locks[hash(key) % len(_locks)]
    if hit and lock.locked():
        return hit[1]
    with lock:
        newer = _cache.get(key)
        if newer and time.time() - newer[0] < FRESH:
            return newer[1]
        try:
            value = build()
        except (BadRequest, NotFound):
            raise
        except Exception:
            log.exception("could not build %s", key)
            if hit:
                return hit[1]
            raise
        with _guard:
            if len(_cache) >= KEEP:
                del _cache[min(_cache, key=lambda k: _cache[k][0])]
            _cache[key] = (time.time(), value)
        return value


# ---------- reading what the visitor sent ----------
def symbol(q: dict) -> str:
    found = normalize_symbol(str(q.get("symbol", "")))
    if not SYMBOL.fullmatch(found):
        raise BadRequest("Type an NSE symbol such as RELIANCE or TCS.")
    return found


def number(q: dict, key: str, default: float | None, low: float, high: float) -> float | None:
    raw = q.get(key)
    if raw in (None, ""):
        return default
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise BadRequest(f"{key} must be a number.") from None
    if not math.isfinite(value) or not low <= value <= high:
        raise BadRequest(f"{key} must be between {low:,g} and {high:,g}.")
    return value


def whole(q: dict, key: str, default: int, low: int, high: int) -> int:
    return int(number(q, key, default, low, high))


def moves(q: dict) -> tuple[int, ...]:
    raw = q.get("moves", "10,20,30,40,-10,-20")
    try:
        return tuple(sorted({int(m) for m in str(raw).split(",") if m.strip()}))
    except ValueError:
        raise BadRequest("Targets are whole percentages such as 10 or -20.") from None


def rates(q: dict) -> dict:
    segment = q.get("segment", "Equity delivery")
    if segment not in DEFAULT_RATES:
        raise BadRequest("Pick a kind of trade from the list.")
    sent = q.get("rates") if isinstance(q.get("rates"), dict) else {}
    return {key: number(sent, key, default, 0, 1000) for key, default in DEFAULT_RATES[segment].items()}


def plan(q: dict):
    return (trade.plan, symbol(q), number(q, "capital", 500_000, 1_000, 1e10), number(q, "risk", 1, 0.1, 10),
            number(q, "entry", None, 0.01, 1e7), number(q, "stop", None, 0.01, 1e7), number(q, "reward", 2, 0.5, 10),
            whole(q, "lot", 1, 1, 100_000), whole(q, "days", 21, 1, 260), q.get("drift", "zero"), rates(q),
            number(q, "riskFree", 6.5, 0, 15))


def contract(q: dict) -> tuple:
    return symbol(q), str(q.get("expiry", "")), number(q, "iv", None, 1, 200), number(q, "rate", 6.5, 0, 15)


# path -> (what to call, its arguments). The arguments are also the cache key.
GET = {
    "home": lambda q: (home.home,),
    "odds": lambda q: (home.odds, symbol(q)),
    "market": lambda q: (market.market,),
    "scan": lambda q: (market.scan, str(q.get("list", ""))[:2000], "BSE" if q.get("exchange") == "BSE" else "NSE"),
    "stock": lambda q: (stock.stock, symbol(q)),
    "outlook": lambda q: (stock.outlook, symbol(q)),
    "chart": lambda q: (stock.chart, symbol(q), q.get("span", "1Y")),
    "past": lambda q: (stock.past, symbol(q)),
    "swings": lambda q: (stock.swings, symbol(q), whole(q, "size", 10, 5, 25)),
    "drivers": lambda q: (stock.drivers, symbol(q)),
    "direction": lambda q: (odds.direction, symbol(q), whole(q, "horizon", 20, 1, 60), number(q, "threshold", 0, 0, 20)),
    "targets": lambda q: (odds.targets, symbol(q), whole(q, "days", 126, 1, 260), q.get("drift", "zero"),
                          number(q, "custom", 12, -50, 100), moves(q), number(q, "target", 20, 1, 200), number(q, "stop", 8, 1, 50)),
    "headlines": lambda q: (headlines.stock_headlines, symbol(q)),
    "headlines/market": lambda q: (headlines.market_headlines,),
    "trade": lambda q: (trade.setup, symbol(q)),
    "intraday": lambda q: (session.session, symbol(q), q.get("interval", "5m"), whole(q, "opening", 15, 15, 30), whole(q, "sessions", 1, 1, 3)),
    "options": lambda q: (fno.setup, *contract(q)),
    "options/theory": lambda q: (fno.theory, *contract(q), whole(q, "strikes", 8, 4, 20)),
    "options/implied": lambda q: (fno.implied, symbol(q), str(q.get("expiry", "")), number(q, "rate", 6.5, 0, 15), q.get("kind", "Call"),
                                  number(q, "strike", 0, 0, 1e8), number(q, "premium", 0, 0, 1e8)),
}
POST = {
    "trade/plan": plan,
    "headlines/score": lambda q: (headlines.score, str(q.get("text", ""))),
    "options/payoff": lambda q: (fno.payoff, *contract(q), whole(q, "lot", 1, 1, 100_000), q.get("legs")),
}


async def body(request: Request) -> bytes:
    data = b""
    async for part in request.stream():
        data += part
        if len(data) > MAX_BODY:
            raise BadRequest("That file is too large. An option-chain CSV is well under 2 MB.")
    return data


def shared_for() -> dict[str, str]:
    """A CDN may hand one answer to everyone, and the previous one while it fetches the next: for longer when prices stand still."""
    now = now_ist()
    moving = market_open(now) or market_open(now + timedelta(hours=1))
    return {"Cache-Control": f"public, max-age=0, s-maxage={FRESH}, stale-while-revalidate={FRESH if moving else 3600}"}


async def answer(work, shared: bool = False):
    """Run the calculation off the event loop and turn its problems into messages people can act on."""
    try:
        return JSONResponse(await run_in_threadpool(work), headers=shared_for() if shared else None)
    except BadRequest as err:
        return JSONResponse({"error": str(err)}, status_code=400)
    except NotFound as err:
        return JSONResponse({"error": str(err)}, status_code=404)
    except Exception:
        return JSONResponse({"error": "Market data is not available right now."}, status_code=503)


def reader(path: str, choose):
    async def handler(request: Request):
        def work():
            call, *args = choose(dict(request.query_params))
            return cached(f"{path}{args!r}", lambda: call(*args))
        return await answer(work, shared=True)
    return Route(f"/api/{path}", handler)


def poster(path: str, choose):
    async def handler(request: Request):
        try:
            sent = json.loads(await body(request) or b"{}")
        except (BadRequest, ValueError):
            sent = None

        def work():
            if not isinstance(sent, dict):
                raise BadRequest("That request could not be read.")
            call, *args = choose(sent)
            return call(*args)
        return await answer(work)
    return Route(f"/api/{path}", handler, methods=["POST"])


async def chain(request: Request):
    try:
        raw = await body(request)
    except BadRequest as err:
        return JSONResponse({"error": str(err)}, status_code=400)
    return await answer(lambda: fno.chain(symbol(dict(request.query_params)), raw))


async def symbols(_request):
    rows = [{"symbol": s, "name": n} for n, s in INDICES.items() if s != "^INDIAVIX"]
    return JSONResponse(rows + [{"symbol": s, "name": n} for s, n, _ in LARGE_CAPS])


async def page(_request):
    return FileResponse(DIST / "index.html")


async def nothing(_request):
    return JSONResponse({"error": "There is nothing at this address."}, status_code=404)


async def missing(request: Request, _exc):
    """Unknown addresses get the site's own 404 page; files answer plainly."""
    path = request.url.path
    if "." in path.rsplit("/", 1)[-1] or not DIST.is_dir():
        return PlainTextResponse("Not found", status_code=404)
    return FileResponse(DIST / "index.html", status_code=404)


routes = [reader(path, choose) for path, choose in GET.items()] + [poster(path, choose) for path, choose in POST.items()]
routes += [Route("/api/options/chain", chain, methods=["POST"]), Route("/api/symbols", symbols),
           Route("/api/{rest:path}", nothing, methods=["GET", "POST"])]
if DIST.is_dir():
    routes += [Route(f"/{name}", page) for name in SITE_PAGES]
    routes.append(Mount("/", StaticFiles(directory=DIST, html=True)))
app = Starlette(routes=routes, middleware=[Middleware(GZipMiddleware, minimum_size=1000)], exception_handlers={404: missing})


def warm() -> None:
    """Build the slowest shared answers at start-up, so the first visitor does not wait for them."""
    for path in ("home", "market", "scan"):
        call, *args = GET[path]({})
        try:
            cached(f"{path}{args!r}", lambda: call(*args))
        except Exception:
            pass  # already logged; the first request tries again


if __name__ == "__main__":
    import uvicorn

    threading.Thread(target=warm, daemon=True).start()
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8600")), log_level="warning")
