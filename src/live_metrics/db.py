"""TimescaleDB access layer (asyncpg). Batched COPY for trades, upserts for candles."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import asyncpg

from .processor.aggregator import Candle

log = logging.getLogger("db")

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS trades (
    ts             timestamptz      NOT NULL,
    symbol         text             NOT NULL,
    price          double precision NOT NULL,
    qty            double precision NOT NULL,
    trade_id       bigint           NOT NULL,
    is_buyer_maker boolean          NOT NULL
);
SELECT create_hypertable('trades', 'ts', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS trades_symbol_ts ON trades (symbol, ts DESC);

CREATE TABLE IF NOT EXISTS candles (
    symbol      text             NOT NULL,
    bucket      timestamptz      NOT NULL,
    open        double precision NOT NULL,
    high        double precision NOT NULL,
    low         double precision NOT NULL,
    close       double precision NOT NULL,
    volume      double precision NOT NULL,
    trades      integer          NOT NULL,
    vwap        double precision NOT NULL,
    buy_volume  double precision NOT NULL DEFAULT 0,
    sell_volume double precision NOT NULL DEFAULT 0,
    PRIMARY KEY (symbol, bucket)
);
SELECT create_hypertable('candles', 'bucket', if_not_exists => TRUE);
-- Order-flow columns added after the initial schema; keep upgrades of existing DBs idempotent.
ALTER TABLE candles ADD COLUMN IF NOT EXISTS buy_volume  double precision NOT NULL DEFAULT 0;
ALTER TABLE candles ADD COLUMN IF NOT EXISTS sell_volume double precision NOT NULL DEFAULT 0;
"""


def _to_dt(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=UTC)


class Database:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    @classmethod
    async def connect(cls, dsn: str) -> Database:
        pool = await asyncpg.create_pool(dsn, min_size=2, max_size=10)
        return cls(pool)

    async def ensure_schema(self) -> None:
        async with self.pool.acquire() as con:
            await con.execute(SCHEMA)
        log.info("schema ready")

    async def insert_trades(self, rows: list[tuple]) -> None:
        """rows: (ts_ms, symbol, price, qty, trade_id, is_buyer_maker). Uses COPY for speed."""
        records = [
            (_to_dt(ts), symbol, price, qty, trade_id, maker)
            for (ts, symbol, price, qty, trade_id, maker) in rows
        ]
        async with self.pool.acquire() as con:
            await con.copy_records_to_table(
                "trades",
                records=records,
                columns=["ts", "symbol", "price", "qty", "trade_id", "is_buyer_maker"],
            )

    async def upsert_candle(self, c: Candle) -> None:
        async with self.pool.acquire() as con:
            await con.execute(
                """
                INSERT INTO candles
                    (symbol, bucket, open, high, low, close, volume, trades, vwap,
                     buy_volume, sell_volume)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (symbol, bucket) DO UPDATE SET
                    high = EXCLUDED.high, low = EXCLUDED.low, close = EXCLUDED.close,
                    volume = EXCLUDED.volume, trades = EXCLUDED.trades, vwap = EXCLUDED.vwap,
                    buy_volume = EXCLUDED.buy_volume, sell_volume = EXCLUDED.sell_volume
                """,
                c.symbol, _to_dt(c.bucket), c.open, c.high, c.low, c.close,
                c.volume, c.trades, c.vwap, c.buy_volume, c.sell_volume,
            )

    async def candles(self, symbol: str, limit: int = 240) -> list[dict]:
        rows = await self.pool.fetch(
            """
            SELECT extract(epoch FROM bucket)::bigint AS t,
                   open AS o, high AS h, low AS l, close AS c, volume AS v,
                   vwap, buy_volume AS bv, sell_volume AS sv
            FROM candles WHERE symbol = $1 ORDER BY bucket DESC LIMIT $2
            """,
            symbol, limit,
        )
        return [dict(r) for r in reversed(rows)]

    async def recent_trades(self, symbol: str, limit: int = 50) -> list[dict]:
        rows = await self.pool.fetch(
            """
            SELECT extract(epoch FROM ts)::double precision AS ts,
                   price, qty, is_buyer_maker AS maker
            FROM trades WHERE symbol = $1 ORDER BY ts DESC LIMIT $2
            """,
            symbol, limit,
        )
        return [dict(r) for r in rows]

    async def close(self) -> None:
        await self.pool.close()
