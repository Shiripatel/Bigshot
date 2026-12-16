# Bigshot

Extensible quantitative market screener. Initial release: moving-average deviation, historical percentile and reversal watchlists.

> Research and paper-trading software. No automatic execution or verified trading recommendations. Market data freshness and provider permissions must be verified.

## Development

```bash
cp .env.example .env
docker compose up --build
```

Frontend: http://localhost:3000 | API: http://localhost:8000/docs

See [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md).
