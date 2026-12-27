"""Pure, auditable research calculations. Signals are NOT execution recommendations."""
import numpy as np
import pandas as pd
from app.india_market import MARKET_TIMEZONE

def local_market_timestamp(value) -> pd.Timestamp:
    date = pd.Timestamp(value)
    if date.tzinfo is None:
        return date.tz_localize(MARKET_TIMEZONE)
    return date.tz_convert(MARKET_TIMEZONE)


def summarize(symbol: str, candles: pd.DataFrame, window: int = 20, history: int = 252) -> dict:
    if not 5 <= window <= 200:
        raise ValueError("window must be between 5 and 200")
    data = candles.copy()
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)
    close = pd.to_numeric(data["Close"], errors="coerce").dropna()
    if len(close) < max(window + 30, 60):
        raise ValueError("insufficient market history")
    ma = close.rolling(window, min_periods=window).mean()
    deviations = (close / ma - 1) * 100
    valid = deviations.dropna()
    sample = valid.tail(history)
    last = float(sample.iloc[-1])
    prior = float(sample.iloc[-2])
    # Empirical percentile, inclusive, using historical sample including current day.
    percentile = float((sample <= last).mean() * 100)
    std = float(sample.std(ddof=1))
    zscore = float((last - sample.mean()) / std) if std > 1e-9 else 0.0
    volume = data["Volume"] if "Volume" in data else pd.Series(dtype=float)
    volume = pd.to_numeric(volume, errors="coerce").dropna()
    relative_volume = float(volume.iloc[-1] / volume.tail(20).mean()) if len(volume) >= 20 and volume.tail(20).mean() > 0 else None
    trend = "contracting" if abs(last) < abs(prior) else "expanding"
    session_timestamp = local_market_timestamp(close.index[-1])
    timestamp = session_timestamp.tz_convert("UTC")
    return {
        "symbol": symbol,
        "price": round(float(close.iloc[-1]), 2),
        "ma": round(float(ma.iloc[-1]), 2),
        "deviation": round(last, 3),
        "zscore": round(zscore, 3),
        "percentile": round(percentile, 1),
        "relative_volume": round(relative_volume, 2) if relative_volume is not None else None,
        "trend": trend,
        "as_of": timestamp.isoformat(),
        "session_date": str(session_timestamp.date()),
        "history": [{"date": str(local_market_timestamp(i).date()), "deviation": round(float(v), 2)}
                    for i, v in valid.tail(90).items()],
    }

def signal(item: dict, threshold: int = 95) -> str:
    if not 80 <= threshold <= 99:
        raise ValueError("threshold must be 80–99")
    pct = item["percentile"]
    gap = item["deviation"]
    if gap > 0 and pct >= threshold:
        return "SHORT_WATCH" if item["trend"] == "contracting" else "EXTENDED"
    if gap < 0 and pct <= 100 - threshold:
        return "LONG_WATCH" if item["trend"] == "contracting" else "OVERSOLD"
    return "NEUTRAL"
