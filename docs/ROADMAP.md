# Delivery roadmap

## v0.1 — Research screener
- [x] Multi-symbol screener
- [x] SMA gap %, empirical percentile, Z-score
- [x] Reversal-watch flags
- [x] Historical mountain chart and watchlist filtering
- [x] Automated 120-second refresh
- [x] Provider failure visibility and data source labeling
- [x] Quant unit tests + frontend static checks
- [ ] CI validation on GitHub

## v0.2 — Broker adapter
- [ ] Upstox / Angel One adapter under a common interface
- [ ] Authenticated market data, candle aggregation, rate limits and market-hours state
- [ ] Freshness SLA, retries, heartbeat and outage banner
- [ ] Data entitlement and redistribution assessment

## v0.3 — Data backbone
- [ ] PostgreSQL/TimescaleDB and schema migrations
- [ ] Redis pub/sub, reliable event handling and scheduled scans
- [ ] User watchlists, alerts and historical signal records
- [ ] RBAC, operational metrics and audit trail

## v0.4 — Validation
- [ ] Event-based backtests with slippage and transaction fees
- [ ] Walk-forward evaluation and cross-sectional benchmarks
- [ ] Paper portfolio and risk limits

## Short research integration
- [x] Short-first screen ordering and default filter
- [x] Optional Vibe-Trading research-session bridge and dated short-thesis prompt
- [x] Mock upstream API tests and local-only deployment configuration
- [ ] Verify pinned sidecar end-to-end with a configured LLM on a Docker host
- [ ] Independently validate short-specific backtest results with realistic borrowing, fees, slippage and holding rules
