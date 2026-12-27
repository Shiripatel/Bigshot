"""India-only scope is enforced before provider and research calls."""
from unittest.mock import patch, MagicMock

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.india_market import normalize_symbol, verify_equity_metadata
from app.main import app, retrieve
from app.quant import summarize

META = {
    "symbol": "RELIANCE.NS", "currency": "INR", "instrumentType": "EQUITY",
    "exchangeName": "NSI", "exchangeTimezoneName": "Asia/Kolkata",
}


def candles(tz="Asia/Kolkata"):
    return pd.DataFrame(
        {"Close": np.linspace(100, 120, 100), "Volume": [1000]*100},
        index=pd.date_range("2025-01-02", periods=100, freq="B", tz=tz),
    )


def test_india_symbols_normalized_and_exchange_explicit():
    for raw, expected in [(" reliance.ns ", "RELIANCE.NS"), ("500325.bo", "500325.BO"),
                          ("M&M.NS", "M&M.NS"), ("BAJAJ-AUTO.NS", "BAJAJ-AUTO.NS")]:
        assert normalize_symbol(raw) == expected
    for raw in ["AAPL", "RELIANCE", "BTC-USD", "0700.HK", "^NSEI", "EURINR=X",
                "../RELIANCE.NS", "FOO.NS.BO", "FOO-.US"]:
        with pytest.raises(ValueError):
            normalize_symbol(raw)


def test_provider_identity_required_for_nse_and_bse():
    assert verify_equity_metadata("RELIANCE.NS", META) == {
        "exchange":"NSE", "currency":"INR", "instrument_type":"EQUITY"}
    bse = {**META,"symbol":"500325.BO","exchangeName":"BSE"}
    assert verify_equity_metadata("500325.BO", bse)["exchange"] == "BSE"
    for meta in ({}, {**META,"currency":"USD"}, {**META,"instrumentType":"ETF"},
                 {**META,"exchangeName":"NMS"}, {**META,"symbol":"OTHER.NS"},
                 {**META,"exchangeTimezoneName":"America/New_York"}):
        with pytest.raises(ValueError, match="verify"):
            verify_equity_metadata("RELIANCE.NS", meta)


def test_screener_rejects_mixed_foreign_watchlist_before_fetch():
    client = TestClient(app)
    with patch("app.main.retrieve") as fetch:
        for symbols in ("AAPL", "RELIANCE.NS,MSFT", "BTC-USD", "RELIANCE.NS,RELIANCE.ns", "^NSEI"):
            response = client.get("/api/v1/screener", params={"symbols":symbols})
            assert response.status_code == 422
            assert response.json()["detail"]
        fetch.assert_not_called()


def test_screener_disambiguates_exchange_and_accepts_nse_ampersand():
    client = TestClient(app)
    def fake_retrieve(symbol, window):
        exchange = "NSE" if symbol.endswith(".NS") else "BSE"
        return {**summarize(symbol, candles(), window), "exchange":exchange,
                "currency":"INR","instrument_type":"EQUITY"}
    with patch("app.main.retrieve", side_effect=fake_retrieve) as fetch:
        response = client.get("/api/v1/screener", params={"symbols":"m&m.ns,500325.bo"})
        assert response.status_code == 200
        assert {call.args[0] for call in fetch.call_args_list} == {"M&M.NS", "500325.BO"}
        data = response.json()
        assert data["market"] == "IN"
        assert data["currency"] == "INR"
        assert data["timezone"] == "Asia/Kolkata"
        assert {item["exchange"] for item in data["results"]} == {"NSE", "BSE"}


def test_retrieve_rejects_unsupported_instrument_and_does_not_cache():
    ticker = MagicMock()
    ticker.history.return_value = candles()
    ticker.history_metadata = {**META, "instrumentType":"ETF"}
    with patch("app.main._cache", {}), patch("app.main.yf.Ticker", return_value=ticker):
        with pytest.raises(ValueError, match="verify"):
            retrieve("RELIANCE.NS", 20)
        ticker.history_metadata = META
        item = retrieve("RELIANCE.NS", 20)
        assert item["exchange"] == "NSE"
        assert item["currency"] == "INR"
        assert ticker.history.call_count == 2


def test_retrieve_rejects_foreign_before_provider():
    with patch("app.main.yf.Ticker") as ticker:
        with pytest.raises(ValueError, match="Indian equities only"):
            retrieve("AAPL", 20)
        ticker.assert_not_called()


@pytest.mark.parametrize("tz", ["Asia/Kolkata", None])
def test_daily_bar_session_date_is_ist_not_previous_utc_date(tz):
    data = candles(tz)
    item = summarize("RELIANCE.NS", data)
    wanted = str(data.index[-1].date())
    assert item["session_date"] == wanted
    assert item["history"][-1]["date"] == wanted
    assert item["as_of"][:10] != wanted  # midnight IST is previous UTC date
    assert item["as_of"].endswith("+00:00")
