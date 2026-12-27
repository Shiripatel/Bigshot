# Architecture decision record — Bigshot v0.1

## Why modular monolith?
Maintain independently testable data providers, indicators, strategy logic and API boundaries before adding Redis, TimescaleDB or microservices. Initial operation needs only two containers (API + UI).

## Data flow
India-only NSE/BSE ticker validation → Yahoo historical daily OHLCV and INR cash-equity metadata verification → in-process 120s cache → vectorized rolling SMA / deviation percentile / z-score → REST API → polling frontend (120s).

Yahoo data is not an exchange-grade real-time feed. This release cannot claim live execution-quality signals. If Yahoo fails, API reports the error; the UI retains old data but does not fabricate new values.

## Future upgrades
1. Introduce canonical symbol master and exchange-calendar aware timestamping; separate event time from ingestion time.
2. Add broker-adapter protocol, credential storage, WebSocket consumption, bounded reconnect + heartbeat, lag monitor.
3. Persist normalized bars and tick streams with TimescaleDB; Redis fan-out.
4. Add scheduled screen runs and alert deduplication, cooldowns and replayable audit trail.
5. Establish tenant isolation, RBAC, observability, migrations, data entitlements and load tests before multi-user deployment.

## Research caveats
Signals flag overextension, not expected profit. Percentile is calculated on a rolling window including the current observation; this is descriptive, not a forward-looking probability. Historical strategy tests need point-in-time universe membership, corporate-action handling, transaction costs, borrow availability and slippage.

## Optional short research boundary

Bigshot ranks contracting positive-gap extremes before expanding positive-gap extremes; these are research flags, not probabilities. A manual short-research request validates the selected server-side bar and signal, then creates one Vibe-Trading research session through its authenticated HTTP API. The upstream source is pinned and runs in a separate optional container with an isolated persistent volume. No auto-refresh calls the agent. The browser opens the exact session in the upstream workspace; no broker or order API is bridged. See [integration setup](VIBE_RESEARCH.md).


## India market boundary

- NSE (`.NS`) and BSE (`.BO`) suffixes are mandatory and normalized before
  provider access and before research submission. Mixed or foreign watchlists
  are rejected before market fetches. Exchange, instrument type, symbol, currency
  and timezone metadata must agree before prices enter the cache or UI.
- Market, exchange and INR are explicit in API responses. The daily session
  date is calculated in Asia/Kolkata; `as_of` remains UTC for machine consumers.
- Short signals are cash-equity research flags, not verified instrument
  eligibility or executable orders. The research prompt requires Indian data,
  Indian benchmarks and current exchange/SEBI eligibility and settlement
  constraints; actual intraday, SLB and derivatives testing is separate.
- The upstream Vibe UI is independently multi-market. Bigshot's fixed bridge
  is India-only; the upstream workspace is not forked or sandboxed to India.
