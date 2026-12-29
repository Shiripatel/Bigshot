"""Read-only NSE/BSE equity derivatives data via Upstox.

The BOD master is broker-listed coverage, not a regulatory eligibility guarantee.
Never infer F&O membership, prices, or liquidity from cash ticker strings.
"""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from threading import Lock
from urllib.parse import quote
import gzip
import io
import json
import math
import os
import re
import time

import httpx
import pandas as pd

IST = ZoneInfo("Asia/Kolkata")
MASTER_URL = "https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz"
API_URL = "https://api.upstox.com"
KEY_PATTERN = r"^(NSE|BSE)_(EQ|INDEX)\|[A-Za-z0-9][A-Za-z0-9 .&_-]{0,79}$"
MASTER_TTL = 3600

class DataUnavailable(Exception):
    pass


def normalize_key(key: str) -> str:
    key = key.strip()
    if not re.fullmatch(KEY_PATTERN, key):
        raise ValueError("Select an Indian NSE/BSE F&O underlying from the instrument master")
    return key


def _number(value, positive=False):
    if isinstance(value, bool):
        return None
    try:
        x = float(value)
        return x if math.isfinite(x) and (x > 0 if positive else x >= 0) else None
    except (ValueError, TypeError, OverflowError):
        return None


def _expiry(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return datetime.fromtimestamp(value / 1000, IST).date()
    return date.fromisoformat(value)


def build_universe(rows: list, today: date) -> dict:
    """Use exact underlying identities and active unexpired derivative rows."""
    if not isinstance(rows, list):
        raise DataUnavailable("Invalid instrument master")
    # The complete BOD master also contains equity/index identity rows. Require
    # an exact linked identity; a derivative-shaped test/orphan row is not enough.
    underlying_keys = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            key = normalize_key(row["instrument_key"])
            segment = key.split("|", 1)[0]
            if row.get("segment") == segment and row.get("exchange") == segment.split("_", 1)[0]:
                if segment.endswith("_EQ") or row.get("instrument_type") == "INDEX":
                    underlying_keys.add(key)
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    underlyings, contracts = {}, {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            exchange = row["exchange"]
            if exchange not in {"NSE", "BSE"} or row["segment"] != f"{exchange}_FO":
                continue
            kind = row["instrument_type"]
            underlying_type = row["underlying_type"]
            if kind not in {"FUT", "CE", "PE"} or underlying_type not in {"EQUITY", "INDEX"}:
                continue
            key = normalize_key(row["underlying_key"])
            if key not in underlying_keys or key.split("|", 1)[0] != f"{exchange}_{'EQ' if underlying_type == 'EQUITY' else 'INDEX'}":
                continue
            contract_key = row["instrument_key"]
            if not re.fullmatch(rf"{exchange}_FO\|[0-9]+", contract_key):
                continue
            expiry = _expiry(row["expiry"])
            lot = _number(row["lot_size"], positive=True)
            strike = _number(row.get("strike_price"), positive=True) if kind != "FUT" else None
            if expiry < today or not lot or not lot.is_integer() or (kind != "FUT" and strike is None):
                continue
            symbol = row["underlying_symbol"]
            trading_symbol = row["trading_symbol"]
            if (not isinstance(symbol, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .&_-]{0,79}", symbol)
                    or not isinstance(trading_symbol, str) or not trading_symbol or len(trading_symbol) > 150):
                continue
            item = {"key": contract_key, "underlying_key": key, "exchange": exchange,
                    "kind": kind, "expiry": expiry.isoformat(), "strike": strike,
                    "lot_size": int(lot), "trading_symbol": trading_symbol}
            contracts.setdefault(key, {})[contract_key] = item
            underlyings[key] = {"key": key, "symbol": symbol, "exchange": exchange,
                                "instrument_type": underlying_type, "currency": "INR"}
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError):
            continue
    result = {}
    for key, group in contracts.items():
        sorted_contracts = sorted(group.values(), key=lambda c: (c["expiry"], c["kind"], c["strike"] or 0, c["key"]))
        result[key] = {**underlyings[key], "contracts": sorted_contracts}
    if not result:
        raise DataUnavailable("Instrument master contains no active Indian equity/index F&O")
    return result


_master_lock = Lock()
_master = None

def load_universe():
    global _master
    today = datetime.now(IST).date()
    with _master_lock:
        if _master and _master[0] == today and time.monotonic() - _master[1] < MASTER_TTL:
            return _master[2], _master[3]
        try:
            with httpx.Client(timeout=25, follow_redirects=False) as client:
                response = client.get(MASTER_URL)
                response.raise_for_status()
                data = response.content
                if len(data) > 30_000_000:
                    raise DataUnavailable("Instrument master exceeds size limit")
                if data[:2] == b"\x1f\x8b":
                    with gzip.GzipFile(fileobj=io.BytesIO(data)) as compressed:
                        data = compressed.read(150_000_001)
                if len(data) > 150_000_000:
                    raise DataUnavailable("Decompressed instrument master exceeds size limit")
                rows = json.loads(data)
            items = build_universe(rows, today)
        except (httpx.HTTPError, ValueError, OSError) as exc:
            raise DataUnavailable("Upstox F&O instrument master unavailable") from exc
        fetched_at = datetime.now(timezone.utc).isoformat()
        _master = (today, time.monotonic(), items, fetched_at)
        return items, fetched_at


def token_configured():
    return bool(os.getenv("UPSTOX_MARKET_DATA_TOKEN", "").strip())


def api_get(path, *, params=None):
    """Only fixed, read-only market data routes; token never reaches the browser."""
    token = os.getenv("UPSTOX_MARKET_DATA_TOKEN", "").strip()
    if not token:
        raise DataUnavailable("Configure UPSTOX_MARKET_DATA_TOKEN on the API server")
    try:
        with httpx.Client(base_url=API_URL, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                          timeout=20, follow_redirects=False) as client:
            response = client.get(path, params=params)
            if response.status_code in {401, 403}:
                raise DataUnavailable("Upstox market-data token expired or access was denied")
            if response.status_code == 429:
                raise DataUnavailable("Upstox rate limit reached; retry later")
            response.raise_for_status()
            value = response.json()
            if value.get("status") != "success" or not isinstance(value.get("data"), dict):
                raise DataUnavailable("Invalid Upstox data response")
            return value["data"]
    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        raise DataUnavailable("Upstox market data unavailable") from exc


def candles_for(key: str, today=None):
    """Completed prior-date underlying bars, not futures or premium history."""
    key = normalize_key(key)
    end = (today or datetime.now(IST).date()) - timedelta(days=1)
    start = end - timedelta(days=730)
    data = api_get(f"/v3/historical-candle/{quote(key, safe='')}/days/1/{end}/{start}")
    try:
        candles = pd.DataFrame(data["candles"], columns=["Timestamp", "Open", "High", "Low", "Close", "Volume", "OI"])
        if candles.empty:
            raise ValueError("no candles")
        candles.index = pd.to_datetime(candles.pop("Timestamp"), utc=True)
        candles = candles.sort_index()
        candles = candles[~candles.index.duplicated(keep="last")]
        candles = candles[[start <= day <= end for day in candles.index.tz_convert(IST).date]]
        candles = candles[pd.to_numeric(candles["Close"], errors="coerce").map(lambda x: math.isfinite(x) and x > 0)]
        if candles.empty:
            raise ValueError("no valid completed candles")
        return candles
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise DataUnavailable("Missing or malformed historical candles") from exc


def public_underlying(item):
    contracts = item["contracts"]
    return {k: v for k, v in item.items() if k != "contracts"} | {
        "futures_count": sum(c["kind"] == "FUT" for c in contracts),
        "options_count": sum(c["kind"] in {"CE", "PE"} for c in contracts),
        "expiry_dates": sorted({c["expiry"] for c in contracts}),
    }


def select_contracts(item, expiry, reference):
    contracts = [c for c in item["contracts"] if c["expiry"] == expiry]
    if not contracts:
        raise ValueError("Expiry not listed for this underlying")
    futures = [c for c in contracts if c["kind"] == "FUT"]
    options = [c for c in contracts if c["kind"] in {"CE", "PE"}]
    strikes = sorted({c["strike"] for c in options}, key=lambda s: (abs(s-reference), s))[:7] if reference else []
    return futures + sorted([c for c in options if c["strike"] in strikes], key=lambda c: (c["strike"], c["kind"]))


def _matching_quotes(data, allowed):
    return {row["instrument_token"]: row for row in data.values()
            if isinstance(row, dict) and row.get("instrument_token") in allowed}


def _best(depth, side):
    try:
        row = depth[side][0]
        return _number(row["price"], positive=True) if _number(row["quantity"], positive=True) else None
    except (TypeError, KeyError, IndexError):
        return None


def contract_snapshot(item, expiry, reference):
    selected = select_contracts(item, expiry, reference)
    keys = [c["key"] for c in selected]
    quote_rows, greek_rows, warnings = {}, {}, []
    if keys:
        try:
            quote_rows = _matching_quotes(api_get("/v2/market-quote/quotes", params={"instrument_key": ",".join(keys)}), set(keys))
        except DataUnavailable as exc:
            warnings.append(str(exc))
        option_keys = [c["key"] for c in selected if c["kind"] in {"CE", "PE"}]
        if option_keys and quote_rows:
            try:
                greek_rows = _matching_quotes(api_get("/v3/market-quote/option-greek", params={"instrument_key": ",".join(option_keys)}), set(option_keys))
            except DataUnavailable:
                warnings.append("Option Greeks unavailable")
    contracts = []
    for c in selected:
        q = quote_rows.get(c["key"], {})
        g = greek_rows.get(c["key"], {})
        bid, ask = _best(q.get("depth"), "buy"), _best(q.get("depth"), "sell")
        spread = round(100 * (ask-bid) / ((ask+bid)/2), 3) if bid and ask and ask >= bid else None
        # Negative option delta/theta are valid, unlike price/volume.
        def greek(name):
            value = g.get(name)
            return value if isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value) else None
        contracts.append({**c, "last_price": _number(q.get("last_price"), positive=True), "oi": _number(q.get("oi")),
                          "volume": _number(q.get("volume")), "bid": bid, "ask": ask, "spread_pct": spread,
                          "quote_timestamp": q.get("timestamp"), "last_trade_time": q.get("last_trade_time"),
                          "iv": greek("iv"), "delta": greek("delta"), "theta": greek("theta"),
                          "gamma": greek("gamma"), "vega": greek("vega")})
    if any(not c["quote_timestamp"] for c in contracts):
        warnings.append("Some contracts have no verified quote timestamp; treat their data as unavailable for execution")
    return {"contracts": contracts, "warnings": warnings, "reference_price": reference,
            "generated_at": datetime.now(timezone.utc).isoformat(), "expiry": expiry}
