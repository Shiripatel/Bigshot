# Architecture decision record — Bigshot F&O v0.2

## Why modular monolith?

Maintain independently testable data providers, indicators, strategy logic and
API boundaries before adding Redis, TimescaleDB or microservices. Local operation
needs API + UI; the Vibe research service is optional.

## India F&O-only data flow

Upstox BOD instrument master → filter NSE_FO/BSE_FO equity/index FUT/CE/PE
contracts and expiry → group by exact exchange underlying key → select watchlist
(up to 15) → prior-date daily underlying OHLCV → rolling SMA/deviation percentile/
Z-score → rank bearish setup candidates → inspect actual listed futures + options
at selected expiry → quote snapshots / Greeks → optional explicit Vibe review.

The master is broker-listed coverage, not a regulatory security master. Exchange
and key identities must match. Distinguish prior daily underlying signals from
actual derivative prices, premiums, lot size, OI, and bid/ask. Missing data is
explicitly nullable or an error. Machine timestamps are UTC; market session
dates are Asia/Kolkata. No synthetic quote or cross-market fallback.

## Read-only provider and research boundaries

Bigshot calls only the documented instrument master, historical candles and
market quote endpoints and accepts an authorized server-side Analytics Token.
No broker execution, portfolio or order API is exposed. The UI's polling is
opt-in, bounded to 15 underlyings. Contract snapshots are on demand. See
[FO_MARKET.md](FO_MARKET.md) for limitations and provenance.

A manual short research request validates the underlying's current master
membership, server-side bar and signal, creates one authenticated Vibe research
session, and sends a derivatives-only fixed prompt. Upstream remains separately
containerized, pinned, independent and multi-market. No automatic model call or
execution integration. See [VIBE_RESEARCH.md](VIBE_RESEARCH.md).

## Research caveats

A positive-gap extreme is not a forward-looking probability. The descriptive
percentile uses a rolling history including the current observation. Historical
validation requires point-in-time universe, actual expired derivative contracts,
corporate-action treatment, exchange calendars, margin, transaction costs,
bid/ask/spread, settlement and expiry/roll modelling. Daily bars are insufficient
for intraday execution tests.

## Future upgrades

1. Validate real data and provider entitlements; implement exchange calendar,
   F&O ban/surveillance status and quote freshness SLA.
2. Full-universe scheduled scan, rate limiting, streaming market-data adapter,
   bounded reconnect, heartbeat, lag monitor.
3. Persistent normalized bars/quotes, point-in-time contract master and alert journal.
4. Contract-level OI change, synchronized futures basis and option-spread analysis.
5. Robust historical contract backtests and paper portfolio risk reporting.
6. Tenant isolation, RBAC, observability, migrations, security and load tests.
