# Architecture decision record — Bigshot v0.1

## Why modular monolith?
Maintain independently testable data providers, indicators, strategy logic and API boundaries before adding Redis, TimescaleDB or microservices. Initial operation needs only two containers (API + UI).

## Data flow
Yahoo historical daily OHLCV → in-process 120s cache → vectorized rolling SMA / deviation percentile / z-score → REST API → polling frontend (120s).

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
