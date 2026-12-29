"""Narrow, opt-in bridge to the Vibe-Trading v0.1.21 research session API.

Only server-derived screening evidence is submitted. This module has no broker,
order, shell, scheduler or generic upstream-proxy functions.
"""
from dataclasses import dataclass
import os
import re

import httpx
from app.fo_market import normalize_key

SHORT_CANDIDATES = frozenset({"SHORT_WATCH", "EXTENDED"})


@dataclass(frozen=True)
class ResearchConfig:
    url: str
    key: str

    @classmethod
    def from_env(cls) -> "ResearchConfig | None":
        key = os.getenv("VIBE_RESEARCH_API_KEY", "").strip()
        if os.getenv("VIBE_RESEARCH_ENABLED") != "1" or not key:
            return None
        # Deployment configuration, never a browser-supplied URL.
        url = os.getenv("VIBE_RESEARCH_URL", "http://127.0.0.1:8899").rstrip("/")
        return cls(url, key)


class ResearchUnavailable(Exception):
    """Sanitized failure suitable for showing in the local dashboard."""


def short_priority(item: dict) -> tuple:
    """Confirmation first, then overextension. Not a probability of profit."""
    bucket = {"SHORT_WATCH": 0, "EXTENDED": 1}.get(item["signal"], 2)
    return bucket, -abs(item["zscore"]), item["symbol"]


def short_prompt(item: dict, window: int, threshold: int) -> str:
    if item["signal"] not in SHORT_CANDIDATES:
        raise ValueError("Research is limited to positive-gap short candidates")
    key = normalize_key(item["key"])
    exchange = key.split("_", 1)[0]
    if (item.get("exchange") != exchange or item.get("currency") != "INR"
            or item.get("instrument_type") != ("INDEX" if "_INDEX|" in key else "EQUITY")
            or item.get("fo_listed") is not True):
        raise ValueError("Research requires a verified NSE/BSE F&O-listed underlying")
    volume = "unavailable" if item["relative_volume"] is None else f'{item["relative_volume"]}x'
    return f"""India-only F&O research: bearish setup review for {item['symbol']} on {exchange} ({key}).

Bigshot screen (Upstox prior-date daily underlying bars; not a derivative contract quote):
- Underlying: {item['instrument_type']}; exchange: {exchange}; currency: INR
- Trading session date (IST): {item['session_date']}; bar timestamp (UTC): {item['as_of']}
- Broker instrument master fetched (UTC): {item['master_fetched_at']}
- Listed contracts: {item['futures_count']} futures, {item['options_count']} options
- Close: INR {item['price']}; {window}-session SMA: INR {item['ma']}
- Gap: {item['deviation']}%; empirical percentile: {item['percentile']}%; threshold: {threshold}%
- Z-score: {item['zscore']}; relative volume: {volume}
- Gap trend: {item['trend']}; flag: {item['signal']}

Research ONLY NSE/BSE equity and index futures and options. Underlying prices are
signal evidence, not executable instruments. Exclude cash/SLB shorts, forex,
commodities, crypto and foreign markets. Use Indian benchmarks and INR.
Explain the strongest argument AGAINST the bearish thesis, squeeze/gap risk,
catalysts and conditions that would confirm or invalidate the thesis.
Independently verify current exchange/SEBI F&O eligibility, expiry, lot size,
physical settlement where applicable, margin, trading restrictions and liquidity.
Compare short futures, long puts, and defined-risk bearish option spreads as
distinct research scenarios. Short puts are not bearish; uncovered short calls
have potentially unlimited losses. Do not recommend uncovered short options.
Contract quote data is NOT provided in this prompt. Never invent prices,
premiums, IV, Greeks, OI, spreads, volume or basis. If actual identified
contract data is unavailable, return an evidence gap, not an executable setup.
Draft reproducible historical validation: point-in-time universe and contract
master, expired contract and underlying history, corporate actions, expiry/roll,
margin and settlement, STT, brokerage, exchange/SEBI fees, GST, stamp duty,
bid/ask and slippage. Use only information available at signal close, test the
next executable session, separate in-sample and out-of-sample and compare a baseline.
Daily bars cannot validate intraday fills; require suitable intraday contract data.
Report sample size, drawdown and adverse excursions if tested; never imply
a test ran without verified results. Do not execute generated code, activate
schedules, connect brokers, place orders, or suggest position sizing.
Return sourced research, limitations and an explicit evidence-quality conclusion,
not a trade instruction or guaranteed reversal."""


def start_research(config: ResearchConfig, item: dict, window: int, threshold: int,
                   *, transport: httpx.BaseTransport | None = None) -> dict:
    """Create one session and send one prompt; never retry uncertain writes."""
    prompt = short_prompt(item, window, threshold)
    with httpx.Client(
        base_url=config.url,
        headers={"Authorization": f"Bearer {config.key}"},
        timeout=httpx.Timeout(20.0, connect=4.0),
        follow_redirects=False,
        trust_env=False,
        transport=transport,
    ) as client:
        try:
            ready = client.get("/ready")
            if ready.status_code == 503:
                raise ResearchUnavailable("Vibe-Trading is running but its model is not ready. Check Vibe Settings.")
            ready.raise_for_status()
            response = client.post("/sessions", json={"title": f"Bigshot short review: {item['symbol']}"})
            response.raise_for_status()
            session_id = response.json().get("session_id")
            if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", session_id):
                raise ResearchUnavailable("Vibe-Trading did not return a valid research session. Check its history.")
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            raise ResearchUnavailable("Vibe-Trading is unavailable or rejected session creation. Check its setup and history before retrying.") from exc

        try:
            message = client.post(f"/sessions/{session_id}/messages", json={"content": prompt})
            message.raise_for_status()
            receipt = message.json()
            accepted = isinstance(receipt, dict) and isinstance(receipt.get("attempt_id"), str)
            if not accepted:
                raise ValueError("missing attempt receipt")
            state = "submitted"
        except (httpx.HTTPError, ValueError):
            # A timeout may have occurred after the agent accepted the message.
            # Preserve the session and let the user inspect it rather than retry.
            state = "unconfirmed"
    return {"session_id": session_id, "state": state, "symbol": item["symbol"],
            "as_of": item["as_of"], "session_date": item["session_date"]}
