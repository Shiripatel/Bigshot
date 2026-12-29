"""India-only F&O research API. No execution endpoints."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from threading import Lock
import os
import time

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from fastapi.middleware.cors import CORSMiddleware
from app.quant import summarize, signal
from app.india_market import MARKET_TIMEZONE
from app.fo_market import (DataUnavailable, normalize_key, load_universe, candles_for,
                           public_underlying, token_configured, contract_snapshot)
from app.short_research import (ResearchConfig, ResearchUnavailable, SHORT_CANDIDATES,
                                short_priority, start_research)

app = FastAPI(title="Bigshot F&O Research API", version="0.2.0")
origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["*"])

_cache: dict = {}
_lock = Lock()
TTL = max(120, int(os.getenv("CACHE_TTL_SECONDS", "120")))
MARKET = {"market": "IN", "exchanges": ["NSE", "BSE"], "currency": "INR",
          "timezone": MARKET_TIMEZONE, "scope": "equity_and_index_derivatives"}


def universe_or_503():
    try:
        return load_universe()
    except DataUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


def eligible(key, universe):
    if key not in universe:
        raise HTTPException(422, "Underlying has no verified active NSE/BSE F&O contracts in the broker master")
    return universe[key]


def retrieve(key: str, window: int, item: dict) -> dict:
    cache_key = (key, window)
    with _lock:
        cached = _cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < TTL:
            return {**cached[1], **public_underlying(item), "fo_listed": True}
    data = candles_for(key)
    snapshot = summarize(key, data, window=window)
    with _lock:
        _cache[cache_key] = (time.monotonic(), snapshot)
    return {**snapshot, **public_underlying(item), "fo_listed": True}


@app.get("/health")
def health():
    return {"status": "ok", "provider": "Upstox", "live_exchange_feed": False,
            "market_data_configured": token_configured(), **MARKET}


@app.get("/api/v1/universe")
def universe():
    items, fetched_at = universe_or_503()
    return {**MARKET, "source": "Upstox BOD equity/index F&O instrument master",
            "master_fetched_at": fetched_at, "market_data_configured": token_configured(),
            "underlyings": sorted([public_underlying(x) for x in items.values()],
                                  key=lambda x: (x["exchange"], x["instrument_type"], x["symbol"]))}


@app.get("/api/v1/screener")
def screener(
    symbols: str = Query(..., max_length=1500),
    window: int = Query(20, ge=5, le=200),
    threshold: int = Query(95, ge=80, le=99),
):
    try:
        names = [normalize_key(s) for s in symbols.split(",") if s.strip()]
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not names or len(names) > 15 or len(set(names)) != len(names):
        raise HTTPException(422, "Select 1–15 unique F&O underlyings")
    universe, fetched_at = universe_or_503()
    # Reject any nonmember before making a historical/quote call.
    selected = {key: eligible(key, universe) for key in names}
    if not token_configured():
        raise HTTPException(503, "Configure UPSTOX_MARKET_DATA_TOKEN on the API server")
    results, errors = [], []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(retrieve, key, window, item): key for key, item in selected.items()}
        for future in as_completed(futures):
            key = futures[future]
            try:
                item = future.result()
                results.append({**item, "signal": signal(item, threshold)})
            except (ValueError, DataUnavailable) as exc:
                errors.append({"symbol": selected[key]["symbol"], "error": str(exc)[:160]})
            except Exception:
                errors.append({"symbol": selected[key]["symbol"], "error": "Underlying history unavailable"})
    results.sort(key=short_priority)
    return {"provider": "Upstox historical candles", "feed_type": "prior_date_daily_underlying",
            "live": False, "generated_at": datetime.now(timezone.utc).isoformat(),
            "master_fetched_at": fetched_at, **MARKET,
            "threshold": threshold, "window": window, "results": results, "errors": errors}


@app.get("/api/v1/contracts")
def contracts(key: str = Query(..., max_length=100), expiry: str = Query(..., max_length=10)):
    try:
        key = normalize_key(key)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    items, fetched_at = universe_or_503()
    item = eligible(key, items)
    if expiry not in public_underlying(item)["expiry_dates"]:
        raise HTTPException(422, "Select a listed expiry")
    try:
        # Use the prior closed daily underlying mark solely to choose near-the-money
        # strikes, never to compute a live basis or mark an option premium.
        snapshot = retrieve(key, 20, item)
        result = contract_snapshot(item, expiry, snapshot["price"])
    except (DataUnavailable, ValueError) as exc:
        raise HTTPException(503, str(exc)) from exc
    return {**result, "underlying": public_underlying(item), "reference_session": snapshot["session_date"],
            "master_fetched_at": fetched_at, "provider": "Upstox contract quote snapshots",
            "live": False, **MARKET}


class ShortResearchRequest(BaseModel):
    symbol: str = Field(max_length=100)  # canonical provider underlying key, not browser ticker
    window: int = Field(ge=5, le=200)
    threshold: int = Field(ge=80, le=99)
    as_of: str = Field(min_length=10, max_length=40)
    signal: str = Field(pattern=r"^(SHORT_WATCH|EXTENDED)$")

    @field_validator("symbol")
    @classmethod
    def indian_fo_key(cls, value: str) -> str:
        return normalize_key(value)


@app.get("/api/v1/short-research/status")
def research_status():
    return {"configured": ResearchConfig.from_env() is not None}


_research_lock = Lock()


@app.post("/api/v1/short-research")
def research_candidate(payload: ShortResearchRequest, request: Request):
    if request.headers.get("origin") not in origins:
        raise HTTPException(403, "Research requests must originate from the local Bigshot UI")
    config = ResearchConfig.from_env()
    if config is None:
        raise HTTPException(503, "Vibe-Trading research integration is not configured")
    if not _research_lock.acquire(blocking=False):
        raise HTTPException(409, "Another research submission is in progress")
    try:
        universe, fetched_at = universe_or_503()
        underlying = eligible(payload.symbol, universe)
        try:
            item = retrieve(payload.symbol, payload.window, underlying)
        except Exception as exc:
            raise HTTPException(503, "Could not verify the latest underlying snapshot") from exc
        flag = signal(item, payload.threshold)
        if flag not in SHORT_CANDIDATES or flag != payload.signal or item["as_of"] != payload.as_of:
            raise HTTPException(409, "The short candidate changed; refresh the screener before researching")
        try:
            return start_research(config, {**item, "signal": flag, "master_fetched_at": fetched_at},
                                  payload.window, payload.threshold)
        except ResearchUnavailable as exc:
            raise HTTPException(502, str(exc)) from exc
    finally:
        _research_lock.release()
