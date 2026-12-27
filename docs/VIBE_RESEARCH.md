# Vibe-Trading integration — Short research

Bigshot remains the screening system. Vibe-Trading is an optional, separately
containerized AI research and strategy-testing workspace, not another screener
or an automated short-selling system. Bigshot is restricted to the Indian
equity market; use explicit NSE (.NS) or BSE (.BO) Yahoo tickers.

## What is implemented

- NSE/BSE tickers are validated before any provider request. Yahoo metadata
  must confirm the exact ticker, Indian exchange, INR, EQUITY and Indian
  timezone before the price is shown. The screen displays Indian session dates
  (IST); automated timestamps retain UTC.
- The default view is SHORT. Positive-gap extremes with a contracting gap rank
  before expanding extremes, then by absolute Z-score within each group.
  Neither group is a calibrated probability of reversal.
- Choose a candidate and explicitly click **Start short research**. The API
  checks that the server's most recent available daily bar and candidate flag
  still match the displayed snapshot, then creates a Vibe session and sends a
  fixed evidence-review prompt. This does not stream or claim completed results.
- The receipt links to the exact Vibe workspace. Research requests ask for
  independent evidence, Indian sector and NIFTY benchmarks, counterarguments,
  catalysts, liquidity, SEBI/exchange short-sale eligibility, SLB and
  broker/holding constraints, and a point-in-time backtest plan using INR
  and Indian transaction-cost components. Review generated strategies
  before manually running anything in the Backtest Lab.
- No order placement, broker credentials, scheduled runs or trade execution
  endpoints are integrated. No AI call happens during automatic screen refresh.

## Run locally (Mac or Linux with Docker Compose v2)

1. From the repository root, copy `.env.example` to `.env` if it doesn't
   exist. Generate a unique local API key (for example, `openssl rand -hex 32`)
   and set `VIBE_RESEARCH_API_KEY` in `.env`. Do not put model or broker
   credentials in this file or commit it.
2. Start the standard app plus the optional Vibe sidecar:

   ```bash
   docker compose -f docker-compose.yml -f docker-compose.vibe.yml up --build -d
   ```

   The first build downloads upstream source at the commit behind v0.1.21 and
   its dependencies. It requires network access, disk space and several GB of
   memory; it can take substantially longer than Bigshot alone.
3. Open <http://localhost:8899/settings>, enter the local API auth key when
   prompted, and configure your chosen LLM provider in Vibe's own Settings.
   Model calls may incur fees. Check that its model is ready. Do not connect
   brokers or add broker credentials to this research instance.
4. Open <http://localhost:3000>, select a short candidate and click
   **Start short research**. Follow the resulting session link. If submission is
   unconfirmed, check that session/history before retrying to avoid duplicate
   model charges.

Without the overlay (`docker compose up --build`), the existing screener runs
normally; the research action is disabled. Stop the optional service with:

```bash
docker compose -f docker-compose.yml -f docker-compose.vibe.yml down
```

Do not use `down -v` unless you intend to delete the Vibe research history.

## Boundary and provenance

Vibe-Trading source: [HKUDS/Vibe-Trading v0.1.21](https://github.com/HKUDS/Vibe-Trading/tree/v0.1.21)
(MIT). The optional Compose build uses upstream commit
`8f0b16649b0f65b907e56e75d557acc45e01443b`. Bigshot uses documented session
HTTP endpoints; no upstream source has been copied into Bigshot.
The bridge is disabled by default. API credentials stay server-side; the
browser cannot choose an upstream URL or send a free-form agent command via
the bridge. The standalone upstream Vibe interface is multi-market; Bigshot does
not expose foreign tickers through its own API or fixed research prompt. When
manually using the upstream Backtest Lab, restrict the strategy to Indian data
and confirm the selected instrument and engine. Upstream shell tools, advisory mode, schedules, automatic paper
settlement and background wake are disabled for this local deployment.
The sidecar uses its own volume, read-only root filesystem and dropped Linux
capabilities. All three browser/API ports bind to loopback only.

This is a single-user localhost integration, not a production auth boundary.
Do not expose it publicly or use it with a broker-connected Vibe instance.
Generated strategies are executable code; the upstream container is not a
guarantee of complete isolation and the agent can use network-enabled research
tools. Keep external credentials limited to research/model access and review
upstream security guidance: https://github.com/HKUDS/Vibe-Trading/blob/v0.1.21/SECURITY.md.

## Research limits

A positive historical percentile and shrinking gap can occur during a strong
uptrend. Daily Yahoo data is delayed or end-of-day; Bigshot is not an intraday
execution feed. There is no verified probability, short availability,
borrow-rate feed, order execution or tested P&L in this integration. A short setup is not proof that a stock can be shorted.
SEBI's [short-selling framework](https://www.sebi.gov.in/legal/circulars/jan-2024/framework-for-short-selling_80448.html)
prohibits naked shorts and requires delivery obligations to be met; check
current exchange eligibility, broker conditions and SLB availability at the
time of a study. Cash intraday, SLB-backed delivery and derivative exposure
are different cases; do not assume that one can substitute for another.
Daily bars cannot validate intraday fills, and the screener does not provide
F&O/SLB eligibility, broker tradeability or live short availability.
Results returned by an AI agent require independent verification.

### Frontend security maintenance

The integration upgrades the existing Next.js 15.3.1 pin to 15.5.31 (the
[December 2026 security release](https://nextjs.org/blog/december-2026-security-release))
and commits a lockfile. This is not a full security remediation: the local
dependency audit still reports transitive PostCSS and sharp advisories. Review
and remediate those and renew the upstream pin before any wider deployment.
