# Bigshot

India-only short-focused equity and index **futures and options** research terminal.
Screen F&O-listed NSE and BSE underlyings for statistically extreme, contracting
moving-average gaps, then inspect actual listed derivative contracts. No cash-only
trading universe, commodities, currency derivatives, crypto or foreign markets.

> Research and paper-trading software. No automatic execution or validated trading
> recommendations. Daily underlying signals and dated contract quote snapshots are not
> a streaming exchange feed.

## Development

```bash
cp .env.example .env
# Set UPSTOX_MARKET_DATA_TOKEN to your authorized Upstox Analytics Token locally.
docker compose up --build
```

Frontend: http://localhost:3000 | API: http://localhost:8000/docs

The public Upstox beginning-of-day instrument master supplies the current broker-listed
F&O universe; use the read-only [Analytics Token](https://upstox.com/developer/api-documentation/analytics-token/)
for underlying history and futures/options quote snapshots. Never commit the token.
Without it, the instrument master can still be browsed but prices are not fabricated.

See [F&O setup and data limits](docs/FO_MARKET.md), [architecture](docs/ARCHITECTURE.md)
and [roadmap](docs/ROADMAP.md).

## Optional Vibe-Trading short research

Run a separate pinned Vibe-Trading research service alongside Bigshot. Select a short
candidate and explicitly submit its dated underlying evidence for India F&O-only review.
The base screener does not require Vibe. See [local setup and boundaries](docs/VIBE_RESEARCH.md).
