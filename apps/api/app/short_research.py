"""Narrow, opt-in bridge to the Vibe-Trading v0.1.21 research session API.

Only server-derived screening evidence is submitted. This module has no broker,
order, shell, scheduler or generic upstream-proxy functions.
"""
from dataclasses import dataclass
import os
import re

import httpx
from app.india_market import exchange_for_symbol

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
    exchange = exchange_for_symbol(item["symbol"])
    if (item.get("exchange") != exchange or item.get("currency") != "INR"
            or item.get("instrument_type") != "EQUITY"):
        raise ValueError("Research requires a verified INR NSE/BSE equity")
    volume = "unavailable" if item["relative_volume"] is None else f'{item["relative_volume"]}x'
    return f"""India-only research: short setup review for {item['symbol']} on {exchange}.

Bigshot screen (Yahoo Finance daily adjusted data, delayed/end-of-day, not a live quote):
- Market: Indian cash equity; exchange: {exchange}; currency: INR
- Trading session date (IST): {item['session_date']}; provider bar timestamp (UTC): {item['as_of']}
- Close: INR {item['price']}; {window}-session SMA: INR {item['ma']}
- Gap: {item['deviation']}%; empirical percentile: {item['percentile']}%; threshold: {threshold}%
- Z-score: {item['zscore']}; relative volume: {volume}
- Gap trend: {item['trend']}; flag: {item['signal']}

Keep the candidate, benchmarks and strategy universe restricted to Indian NSE/BSE
equities. Use India-specific data and INR; use exchange filings, NSE/BSE notices and
SEBI sources where applicable. Compare with NIFTY 50 or an appropriate Indian
sector benchmark. Independently verify the instrument, dated prices, liquidity,
trend, news and upcoming catalysts. Distinguish an overextended uptrend from
evidence of bearish reversal.
Explain the strongest argument AGAINST the short, squeeze and gap risk, conditions
that would confirm or invalidate the thesis, and any instrument/market-specific
short-sale, borrow, settlement or holding constraints. Verify current SEBI/exchange
short-sale eligibility, F&O availability (not equivalent to a cash short), SLB
availability, broker-specific intraday square-off requirements and delivery obligations.
Separate intraday cash shorts, covered delivery via SLB, and derivatives as distinct
execution modes; do not assume any mode is available or that naked shorts are allowed.
Flag missing evidence, including ASM/GSM, price bands, liquidity and corporate actions.
Draft a reproducible historical validation plan for this exact percentile and
contraction signal: use only information available by each signal close, test the
next executable session, separate in-sample from out-of-sample, model transaction
costs (brokerage, STT, exchange/SEBI fees, GST, stamp duty), slippage and borrow/short
availability. Daily bars cannot validate intraday fills or a same-day square-off;
require suitable intraday data for such a test. Use point-in-time eligibility,
exchange sessions, actual borrow availability for covered delivery and appropriately
sourced Indian contract data for any derivative scenario. Report sample size, drawdown and
adverse excursions, and compare against a baseline. Do not imply a historical test
has run unless it actually has verified results. Do not execute generated code,
activate schedules, connect brokers, place orders, or suggest position sizing.
Return sourced research, limitations and an explicit conclusion about evidence
quality (not a trade instruction or guaranteed reversal)."""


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
