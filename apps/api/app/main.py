"""Market screener API: delayed historical Yahoo data, NOT an exchange real-time feed."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from threading import Lock
import os
import time
import yfinance as yf
from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from fastapi.middleware.cors import CORSMiddleware
from app.quant import summarize, signal
from app.india_market import normalize_symbol, verify_equity_metadata, MARKET_TIMEZONE
from app.short_research import (ResearchConfig, ResearchUnavailable, SHORT_CANDIDATES,
                                short_priority, start_research)

app = FastAPI(title="Bigshot API", version="0.1.0")
origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["*"])

DEFAULT_SYMBOLS = ["ETERNAL.NS", "TRENT.NS", "BEL.NS", "RELIANCE.NS", "TCS.NS", "INFY.NS", "HAL.NS", "HDFCBANK.NS"]
_cache: dict = {}
_lock = Lock()
TTL = int(os.getenv("CACHE_TTL_SECONDS", "120"))

def retrieve(symbol: str, window: int) -> dict:
    symbol = normalize_symbol(symbol)
    key = (symbol, window)
    with _lock:
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < TTL:
            return cached[1]
    ticker = yf.Ticker(symbol)
    data = ticker.history(period="2y", interval="1d", auto_adjust=True)
    if data.empty:
        raise ValueError("provider returned no history")
    identity = verify_equity_metadata(symbol, ticker.history_metadata)
    item = {**summarize(symbol, data, window=window), **identity}
    with _lock:
        _cache[key] = (time.monotonic(), item)
    return item

@app.get("/health")
def health():
    return {"status": "ok", "provider": "yfinance", "live_exchange_feed": False,
            "market": "IN", "exchanges": ["NSE", "BSE"], "currency": "INR", "timezone": MARKET_TIMEZONE}

@app.get("/api/v1/screener")
def screener(
    symbols: str = Query(",".join(DEFAULT_SYMBOLS), max_length=250),
    window: int = Query(20, ge=5, le=200),
    threshold: int = Query(95, ge=80, le=99),
):
    try:
        names = [normalize_symbol(s) for s in symbols.split(",") if s.strip()]
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not names or len(names) > 15 or len(set(names)) != len(names):
        raise HTTPException(422, "Supply 1–15 unique tickers")
    results, errors = [], []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(retrieve, name, window): name for name in names}
        for future in as_completed(futures):
            name = futures[future]
            try:
                item = future.result()
                results.append({**item, "signal": signal(item, threshold)})
            except Exception as exc:
                errors.append({"symbol": name, "error": str(exc)[:160]})
    results.sort(key=short_priority)
    return {"provider": "Yahoo Finance via yfinance", "feed_type": "delayed_or_end_of_day",
            "live": False, "generated_at": datetime.now(timezone.utc).isoformat(),
            "market": "IN", "exchanges": ["NSE", "BSE"], "currency": "INR", "timezone": MARKET_TIMEZONE,
            "threshold": threshold, "window": window, "results": results, "errors": errors}


class ShortResearchRequest(BaseModel):
    symbol: str = Field(max_length=25)
    window: int = Field(ge=5, le=200)
    threshold: int = Field(ge=80, le=99)
    as_of: str = Field(min_length=10, max_length=40)
    signal: str = Field(pattern=r"^(SHORT_WATCH|EXTENDED)$")

    @field_validator("symbol")
    @classmethod
    def indian_equity_only(cls, value: str) -> str:
        return normalize_symbol(value)


@app.get("/api/v1/short-research/status")
def research_status():
    # Configured means the bridge is enabled, not that the service/model is online.
    return {"configured": ResearchConfig.from_env() is not None}


_research_lock = Lock()


@app.post("/api/v1/short-research")
def research_candidate(payload: ShortResearchRequest, request: Request):
    # Mutating an agent session can incur model fees. Restrict browser writes
    # to the configured local frontend; this is not multi-user authentication.
    if request.headers.get("origin") not in origins:
        raise HTTPException(403, "Research requests must originate from the local Bigshot UI")
    config = ResearchConfig.from_env()
    if config is None:
        raise HTTPException(503, "Vibe-Trading research integration is not configured")
    if not _research_lock.acquire(blocking=False):
        raise HTTPException(409, "Another research submission is in progress")
    try:
        try:
            item = retrieve(payload.symbol, payload.window)
        except Exception as exc:
            raise HTTPException(503, "Could not verify the latest market snapshot") from exc
        flag = signal(item, payload.threshold)
        if (flag not in SHORT_CANDIDATES or flag != payload.signal
                or item["as_of"] != payload.as_of):
            raise HTTPException(409, "The short candidate changed; refresh the screener before researching")
        try:
            return start_research(config, {**item, "signal": flag}, payload.window, payload.threshold)
        except ResearchUnavailable as exc:
            raise HTTPException(502, str(exc)) from exc
    finally:
        _research_lock.release()
