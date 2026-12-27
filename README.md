# Bigshot

Short-focused quantitative research screener: moving-average deviation, historical percentile, contraction flags, and optional AI-assisted thesis validation.

> Research and paper-trading software. No automatic execution or verified trading recommendations. Market data freshness and provider permissions must be verified.

## Development

```bash
cp .env.example .env
docker compose up --build
```

Frontend: http://localhost:3000 | API: http://localhost:8000/docs

See [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md).

## Optional Vibe-Trading short research

Run a separate, pinned Vibe-Trading research service alongside Bigshot. Select a short candidate and explicitly submit its dated screen evidence for AI-assisted review; the base screener remains usable without Vibe-Trading. See [local setup and boundaries](docs/VIBE_RESEARCH.md).
