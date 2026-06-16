# live-metrics

Real-time crypto trade analytics. Streams live trades from **Binance**, runs them
through an **event-driven pipeline**, and renders a **live candlestick dashboard** in
the browser — with full history persisted to a time-series database.

> Built to demonstrate a production-shaped real-time data path end to end:
> durable event backbone, stateful stream processing, low-latency fan-out, and a
> reactive UI.

```
Binance WS  ──►  ingestor  ──►  Redpanda  ──►  processor  ──┬──►  TimescaleDB (history)
 (trades)        (Python)       (Kafka API)   (aggregates)  └──►  Redis  ──►  FastAPI /ws  ──►  React dashboard
```

## Why these technologies

| Concern | Choice | Reasoning |
| --- | --- | --- |
| Event backbone | **Redpanda** | Kafka-API compatible, single binary, no ZooKeeper — same code as Kafka, far lighter to run. |
| Storage | **TimescaleDB** | Trades are time-series, not documents. Hypertables + time-bucketing fit far better than a search engine. |
| Real-time fan-out | **Redis pub/sub** | Sub-millisecond broadcast from the processor to every connected WebSocket client, plus a latest-state cache. |
| API / sockets | **FastAPI** | Async-native, first-class WebSockets, typed. |
| Charts | **lightweight-charts** | TradingView's library — the standard for financial candlesticks. |
| Packaging | **uv + pyproject.toml** | Fast, reproducible installs; no `requirements.txt`. |

Elasticsearch was intentionally *not* used: for OHLCV time-series, TimescaleDB is the
correct tool. Picking the right datastore is part of the point.

## Components

- **ingestor** (`lm-ingestor`) — connects to the Binance combined trade stream, normalizes
  each event, and publishes to Redpanda keyed by symbol (preserving per-symbol order).
- **processor** (`lm-processor`) — consumes trades, builds 1-minute OHLCV candles in memory,
  batch-writes raw trades to TimescaleDB (via `COPY`), upserts closed candles, and broadcasts
  live updates over Redis.
- **api** (`lm-api`) — FastAPI service exposing REST history/stats plus a `/ws` WebSocket that
  fans out live ticks and candle updates.
- **web** — React + Vite dashboard with a live candlestick chart, stats, and a trade tape.

## Quick start (Docker — everything)

```bash
cp .env.example .env
docker compose up --build
```

Then open the dashboard at **http://localhost:8080**. API docs at **http://localhost:8000/docs**.

## Local development (hybrid)

Run the infrastructure in Docker, the code on your machine:

```bash
# 1. Infra only
docker compose up -d redpanda timescaledb redis

# 2. Backend (three terminals, or use a process manager)
uv sync
uv run lm-ingestor
uv run lm-processor
uv run lm-api

# 3. Frontend
cd web
npm install
npm run dev        # http://localhost:5173 (proxies /api and /ws to :8000)
```

## API

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/symbols` | Configured symbols |
| GET | `/api/candles?symbol=btcusdt&limit=240` | Historical 1m candles |
| GET | `/api/trades?symbol=btcusdt&limit=50` | Recent raw trades |
| GET | `/api/stats` | Latest per-symbol snapshot (from Redis) |
| WS | `/ws?symbol=btcusdt` | Live ticks + candle updates (omit `symbol` for all) |

## Tests & linting

```bash
uv run pytest        # pure aggregation logic
uv run ruff check    # lint
```

## Configuration

All settings are environment variables prefixed `LM_` (see [.env.example](.env.example)).

## Roadmap

- TimescaleDB continuous aggregates for multi-interval candles (5m / 1h) for free.
- Compression + retention policies on the trades hypertable.
- Prometheus metrics + Grafana dashboard for pipeline throughput/lag.
- Kubernetes manifests / Helm chart.

## License

MIT
