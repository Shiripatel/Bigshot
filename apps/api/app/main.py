"""Market screener API: delayed historical Yahoo data, NOT an exchange real-time feed."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from threading import Lock
import os
import time
import yfinance as yf
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from app.quant import summarize, signal

app = FastAPI(title="Bigshot API", version="0.1.0")
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET"], allow_headers=["*"])

DEFAULT_SYMBOLS = ["ETERNAL.NS", "TRENT.NS", "BEL.NS", "RELIANCE.NS", "TCS.NS", "INFY.NS", "HAL.NS", "HDFCBANK.NS"]
_cache: dict = {}
_lock = Lock()
TTL = int(os.getenv("CACHE_TTL_SECONDS", "120"))

def retrieve(symbol: str, window: int) -> dict:
    key = (symbol, window)
    with _lock:
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < TTL:
            return cached[1]
    data = yf.Ticker(symbol).history(period="2y", interval="1d", auto_adjust=True)
    if data.empty:
        raise ValueError("provider returned no history")
    item = summarize(symbol, data, window=window)
    with _lock:
        _cache[key] = (time.monotonic(), item)
    return item

@app.get("/health")
def health():
    return {"status": "ok", "provider": "yfinance", "live_exchange_feed": False}

@app.get("/api/v1/screener")
def screener(
    symbols: str = Query(",".join(DEFAULT_SYMBOLS), max_length=250),
    window: int = Query(20, ge=5, le=200),
    threshold: int = Query(95, ge=80, le=99),
):
    names = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not names or len(names) > 15 or len(set(names)) != len(names):
        raise HTTPException(422, "Supply 1–15 unique tickers")
    if any(not s.replace(".", "").replace("-", "").isalnum() or len(s) > 25 for s in names):
        raise HTTPException(422, "Invalid ticker")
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
    results.sort(key=lambda x: abs(x["zscore"]), reverse=True)
    return {"provider": "Yahoo Finance via yfinance", "feed_type": "delayed_or_end_of_day",
            "live": False, "generated_at": datetime.now(timezone.utc).isoformat(),
            "threshold": threshold, "window": window, "results": results, "errors": errors}
