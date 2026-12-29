# Delivery roadmap

## v0.1 — Research screener
- [x] Multi-symbol screener
- [x] SMA gap %, empirical percentile, Z-score
- [x] Reversal-watch flags
- [x] Historical mountain chart and watchlist filtering
- [x] Opt-in 120-second watchlist refresh
- [x] Provider failure visibility and data source labeling
- [x] Quant unit tests + frontend static checks
- [ ] CI validation on GitHub

## v0.2 — Broker adapter
- [x] Read-only Upstox historical candles and quote adapter
- [x] Authorized server-side market data token and bounded watchlist
- [ ] Real-provider validation, streaming, rate limit controls and market-hours state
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
- [ ] Independently validate short-specific backtest results with actual expired contracts, margin, fees, slippage and settlement


## India F&O-only scope
- [x] NSE/BSE equity and index underlying universe from broker-listed unexpired F&O contracts
- [x] Canonical provider instrument keys, INR and Asia/Kolkata session dates
- [x] Read-only Upstox data adapter and actual contract expiry/strike/lot/OI/volume/spread/Greek snapshots
- [x] F&O-only Vibe review prompt, no cash short/SLB trading mode
- [ ] Validate real master/quotes on both exchanges and token entitlements
- [ ] Scheduled full-market scan, exchange calendar, contract history and F&O ban checks
- [ ] OI change, synchronized basis, spread ranking, quote/trade-age filters
- [ ] F&O backtesting, expiration/roll, margin, physical settlement and cost model
