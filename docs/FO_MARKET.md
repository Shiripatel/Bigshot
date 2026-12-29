# NSE + BSE F&O data and scope

## Setup

1. Obtain an authorized, read-only Upstox Analytics Token through your Upstox
   Developer Apps account (see the [official guide](https://upstox.com/developer/api-documentation/analytics-token/)).
   Do not use an order-enabled token; do not share the token in chat or commit it.
2. Store it locally in `.env` as `UPSTOX_MARKET_DATA_TOKEN`. Start Bigshot as
   documented in the README. Keep local API/frontend ports private.
3. The F&O watchlist loads the public beginning-of-day Upstox
   [instrument master](https://upstox.com/developer/api-documentation/instruments/).
   Select up to 15 listed underlyings per scan (stock/index, NSE/BSE).
   Scan short candidates or view all screened results. This is not yet a
   continuous whole-market scanner.
4. Select a result, choose a listed expiry, and review futures and near-reference
   puts/calls in the contract table. Refresh quotes explicitly when needed.
5. Optionally start Vibe short research with the selected candidate. Never
   connect a broker or provide credentials to the Vibe service.

## Data separation and limitations

- Universe: use only unexpired `NSE_FO` and `BSE_FO` FUT/CE/PE master
  rows linked to same-exchange equity or index keys. Use exact provider keys,
  not guessed ticker names. The master has an hourly in-process cache, refreshed
  on IST date changes. Fetch time is not exchange publication time; master
  coverage is provider-specific and is not proof of regulatory/broker eligibility,
  liquidity, availability under F&O ban rules, or tradeability. If refreshed master
  cannot be loaded, fail closed instead of silently using a stale list.
- Underlying screener: Upstox
  [Historical Candles V3](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/),
  prior-date daily bars for two years; excludes today's potentially partial bar.
  Corporate-action adjustment methodology and exchange holiday/session handling
  must be verified. Default 20-session moving average; rank contracting positive
  extremes before expanding extremes. No full-market scan or streaming engine.
- Contract table: actual instrument-key-linked
  [full quote snapshots](https://upstox.com/developer/api-documentation/get-full-market-quote/)
  and [option Greeks](https://upstox.com/developer/api-documentation/option-greek/).
  One expiry at a time; futures plus up to seven strikes closest to the prior
  underlying close (not live ATM), paired CE/PE where listed. Weekly option-only
  expiries may have no futures. Lot and strike come from the master; price, depth,
  reported OI and volume from quote data; IV/Greeks from the Greeks endpoint.
  Values are nullable, timestamps shown, never estimated from cash/underlying
  bars. No OI-change, term structure, executable basis, liquidity recommendation,
  or Greek-based strategy ranking yet. IV is shown in provider units.
- Bearish research paths are short futures, long puts, and defined-risk bearish
  option spreads, as distinct hypotheses. Short puts are not bearish and uncovered
  short calls can expose traders to unlimited losses. Verify exchange restrictions,
  margin, settlement and the actual contract before considering a strategy.
- Vibe receives the verified daily underlying snapshot and master coverage counts,
  not the live quote table. Its fixed prompt requires actual contract evidence
  and a point-in-time Indian F&O backtest; if unavailable, report evidence gaps.
  No model calls on auto-refresh. The standalone Vibe UI is still multi-market.
- Provider quotes, master download and authorization are not yet tested against
  a real account in this PR. The tests use mocked responses. Check BSE coverage,
  API entitlements, quote freshness, symbol mapping, and provider data-use rights
  on the intended deployment. No WebSocket streaming, exchange status calendar,
  historical expired contract data, backtest P&L, or execution features are included.

Official exchange context: [NSE equity derivatives specifications](https://www.nseindia.com/products-services/equity-derivatives-contract-specifications).
