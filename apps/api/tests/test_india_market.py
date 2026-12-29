"""Offline F&O universe, market adapter and boundary tests."""
from datetime import date
from unittest.mock import patch
import os

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.fo_market import build_universe, normalize_key, contract_snapshot, candles_for, DataUnavailable
from app.main import app, retrieve
from app.quant import summarize

NSE = "NSE_EQ|INE002A01018"
BSE = "BSE_INDEX|SENSEX"
TODAY = date(2026, 12, 29)
EXPIRY = "2027-01-28"

def row(key=NSE, exchange="NSE", kind="FUT", token="111", **extra):
    return {"exchange":exchange,"segment":exchange+"_FO","instrument_type":kind,
            "underlying_type":"INDEX" if "_INDEX|" in key else "EQUITY","underlying_key":key,
            "underlying_symbol":"SENSEX" if exchange=="BSE" else "RELIANCE",
            "instrument_key":exchange+"_FO|"+token,"expiry":EXPIRY,
            "lot_size":250,"strike_price":200 if kind!="FUT" else 0,
            "trading_symbol":f"TEST {kind} {token}",**extra}

def master():
    return build_universe([{"instrument_key":NSE,"segment":"NSE_EQ","exchange":"NSE"},
                           {"instrument_key":BSE,"segment":"BSE_INDEX","exchange":"BSE","instrument_type":"INDEX"},
                           row(),row(kind="CE",token="112"),row(kind="PE",token="113"),
                           row(BSE,"BSE","FUT","114"),row(BSE,"BSE","PE","115"),
                           row(exchange="MCX"),row(kind="PE",token="116",expiry="2026-12-28"),
                           row(underlying_type="CUR",token="117"),
                           row("NSE_EQ|CASHONLY",kind="EQ",token="118"),
                           row(BSE,"NSE","FUT","119"),row("NSE_EQ|ORPHAN",token="120")],TODAY)

def candles(tz="Asia/Kolkata"):
    return pd.DataFrame({"Close":np.linspace(100,120,100),"Volume":[1000]*100},
        index=pd.date_range("2025-01-02", periods=100, freq="B", tz=tz))

def test_only_equity_index_derivatives_and_unexpired_contracts():
    data=master()
    assert set(data)=={NSE,BSE}
    assert len(data[NSE]["contracts"])==3
    assert len(data[BSE]["contracts"])==2
    assert data[BSE]["instrument_type"]=="INDEX"
    with pytest.raises(DataUnavailable):
        build_universe([row(exchange="MCX")],TODAY)

def test_malformed_cash_foreign_and_direct_contract_keys_rejected():
    for key in ("AAPL","RELIANCE.NS","MCX_FO|1","NSE_FO|123","../NSE_EQ|X",
                "BSE_INDEX|../X","NSE_EQ|X/../Y"):
        with pytest.raises(ValueError):
            normalize_key(key)
    assert normalize_key(NSE)==NSE
    assert normalize_key(BSE)==BSE

def test_universe_and_screen_membership_guard_before_history():
    client=TestClient(app)
    with patch("app.main.load_universe",return_value=(master(),"stamp")),patch("app.main.retrieve") as fetch:
        response=client.get("/api/v1/universe")
        assert {x["key"] for x in response.json()["underlyings"]}=={NSE,BSE}
        for keys in ["AAPL",f"{NSE},NSE_EQ|CASHONLY",f"{NSE},{NSE}","NSE_FO|111"]:
            assert client.get("/api/v1/screener",params={"symbols":keys}).status_code==422
        fetch.assert_not_called()

def test_both_exchanges_screen_and_scope():
    client=TestClient(app)
    with patch("app.main.load_universe",return_value=(master(),"stamp")),patch.dict(os.environ,{"UPSTOX_MARKET_DATA_TOKEN":"test"}),patch("app.main.candles_for",return_value=candles()),patch("app.main._cache",{}):
        r=client.get("/api/v1/screener",params={"symbols":f"{NSE},{BSE}"})
        assert r.status_code==200
        result=r.json()
        assert {x["exchange"] for x in result["results"]}=={"NSE","BSE"}
        assert all(x["fo_listed"] for x in result["results"])
        assert result["live"] is False

def test_no_token_fails_closed():
    with patch("app.main.load_universe",return_value=(master(),"stamp")),patch.dict(os.environ,{},clear=True):
        r=TestClient(app).get("/api/v1/screener",params={"symbols":NSE})
        assert r.status_code==503

def test_candles_sorted_prior_date_only_and_no_invalid_prices():
    data={"candles":[["2026-12-29T00:00:00+05:30",1,1,1,1,1,0],
                      ["2026-12-28T00:00:00+05:30",1,1,1,3,1,0],
                      ["2026-12-27T00:00:00+05:30",1,1,1,-3,1,0],
                      ["2026-12-26T00:00:00+05:30",1,1,1,2,1,0]]}
    with patch("app.fo_market.api_get",return_value=data) as call:
        frame=candles_for(NSE,TODAY)
        assert frame.Close.tolist()==[2,3]
        assert "/days/1/2026-12-28/" in call.call_args.args[0]

def test_contract_rows_match_exact_keys_and_missing_not_zero():
    data=master()[NSE]
    q={"x":{"instrument_token":"NSE_FO|111","last_price":211,"oi":120,"volume":10,
            "timestamp":"2026-12-29T10:00:00+05:30","depth":{"buy":[{"price":210,"quantity":5}],"sell":[{"price":212,"quantity":3}]}},
       "wrong":{"instrument_token":"BSE_FO|113","last_price":999}}
    g={"y":{"instrument_token":"NSE_FO|113","delta":-0.5,"theta":-3,"iv":0.25}}
    with patch("app.fo_market.api_get",side_effect=[q,g]):
        result=contract_snapshot(data,EXPIRY,200)
    by_kind={x["kind"]:x for x in result["contracts"]}
    assert by_kind["FUT"]["last_price"]==211
    assert by_kind["FUT"]["spread_pct"]==pytest.approx(.948,abs=.001)
    assert by_kind["PE"]["last_price"] is None
    assert by_kind["PE"]["theta"]==-3
    assert by_kind["CE"]["oi"] is None
    assert result["warnings"]

def test_contract_endpoint_rejects_wrong_underlying_or_expiry():
    with patch("app.main.load_universe",return_value=(master(),"stamp")),patch("app.main.retrieve") as fetch:
        client=TestClient(app)
        for key,exp in [(NSE,"2026-12-28"),("NSE_EQ|CASHONLY",EXPIRY),("MCX_FO|123",EXPIRY)]:
            assert client.get("/api/v1/contracts",params={"key":key,"expiry":exp}).status_code==422
        fetch.assert_not_called()

def test_data_unavailable_preserves_contract_identity_not_premium():
    with patch("app.fo_market.api_get",side_effect=DataUnavailable("No data")):
        data=contract_snapshot(master()[NSE],EXPIRY,200)
    assert len(data["contracts"])==3
    assert all(c["last_price"] is None and c["oi"] is None for c in data["contracts"])
    assert "No data" in data["warnings"]

@pytest.mark.parametrize("tz",["Asia/Kolkata",None])
def test_daily_bar_session_date_is_ist_not_previous_utc_date(tz):
    data=candles(tz)
    item=summarize(NSE,data)
    wanted=str(data.index[-1].date())
    assert item["session_date"]==wanted
    assert item["history"][-1]["date"]==wanted
    assert item["as_of"][:10]!=wanted
