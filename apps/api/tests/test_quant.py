import pandas as pd
import numpy as np
from app.quant import summarize, signal

def test_indicator_constant_trend():
    index = pd.date_range("2025-01-01", periods=300, freq="B", tz="UTC")
    close = np.linspace(100, 150, len(index))
    df = pd.DataFrame({"Close": close, "Volume": np.full(len(index), 1000)}, index=index)
    item = summarize("TEST.NS", df)
    assert item["price"] == 150.0
    assert len(item["history"]) == 90
    assert 0 <= item["percentile"] <= 100
    assert signal(item) in {"NEUTRAL","EXTENDED","SHORT_WATCH","LONG_WATCH","OVERSOLD"}

def test_signal_requires_contraction():
    item = {"percentile": 99, "deviation": 10, "trend": "expanding"}
    assert signal(item) == "EXTENDED"
    item["trend"] = "contracting"
    assert signal(item) == "SHORT_WATCH"

def test_no_short_for_negative_gap():
    assert signal({"percentile": 98, "deviation": -5, "trend": "contracting"}) == "NEUTRAL"
