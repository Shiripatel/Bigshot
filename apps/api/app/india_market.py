"""Shared India-only market boundary for screening and research."""
import re

INDIA_SYMBOL_PATTERN = r"^[A-Z0-9][A-Z0-9&-]{0,21}\.(NS|BO)$"
INDIA_SYMBOL_ERROR = "Indian equities only: use an explicit NSE .NS or BSE .BO ticker (e.g. RELIANCE.NS, 500325.BO)"
EXCHANGES = {"NS": "NSE", "BO": "BSE"}
PROVIDER_EXCHANGES = {"NSE": {"NSI", "NSE"}, "BSE": {"BSE", "BOM"}}
MARKET_TIMEZONE = "Asia/Kolkata"


def normalize_symbol(value: str) -> str:
    """No ambiguous bare tickers and no requests to overseas exchanges."""
    symbol = value.strip().upper()
    if not re.fullmatch(INDIA_SYMBOL_PATTERN, symbol):
        raise ValueError(INDIA_SYMBOL_ERROR)
    return symbol


def exchange_for_symbol(value: str) -> str:
    return EXCHANGES[normalize_symbol(value).rsplit(".", 1)[1]]


def verify_equity_metadata(symbol: str, meta: dict) -> dict:
    """Require provider evidence of a matching INR cash equity before display.

    A Yahoo suffix alone does not establish instrument type or exchange.
    Missing or conflicting metadata fails closed, not as a guessed stock.
    """
    symbol = normalize_symbol(symbol)
    exchange = exchange_for_symbol(symbol)
    if (not isinstance(meta, dict)
            or str(meta.get("symbol", "")).upper() != symbol
            or meta.get("currency") != "INR"
            or meta.get("instrumentType") != "EQUITY"
            or meta.get("exchangeName") not in PROVIDER_EXCHANGES[exchange]
            or meta.get("exchangeTimezoneName") not in {"Asia/Kolkata", "Asia/Calcutta"}):
        raise ValueError("Provider could not verify this ticker as an INR NSE/BSE equity")
    return {"exchange": exchange, "currency": "INR", "instrument_type": "EQUITY"}
