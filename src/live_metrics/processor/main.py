"""Processor: consume trades from Redpanda, aggregate, persist, and broadcast live updates."""

from __future__ import annotations

import asyncio
import logging
import time

import orjson

from ..config import settings
from ..db import Database
from ..kafka import make_consumer
from ..logging_conf import setup_logging
from ..redis_bus import RedisBus
from .aggregator import Aggregator

log = logging.getLogger("processor")


async def run_async() -> None:
    setup_logging()
    db = await Database.connect(settings.pg_dsn)
    await db.ensure_schema()
    bus = await RedisBus.connect(settings.redis_url)
    consumer = make_consumer()
    await consumer.start()
    log.info("processor started; consuming '%s'", settings.trades_topic)

    agg = Aggregator()
    batch: list[tuple] = []
    last_flush = time.monotonic()

    try:
        async for msg in consumer:
            rec = orjson.loads(msg.value)
            symbol = rec["symbol"]
            price = float(rec["price"])
            qty = float(rec["qty"])
            ts = int(rec["ts"])

            batch.append(
                (ts, symbol, price, qty, int(rec["trade_id"]), bool(rec["is_buyer_maker"]))
            )

            maker = bool(rec["is_buyer_maker"])
            current, closed = agg.add(symbol, price, qty, ts, maker)
            await bus.publish_tick(symbol, price, qty, ts, maker, current)
            if closed is not None:
                await db.upsert_candle(closed)

            now = time.monotonic()
            batch_full = len(batch) >= settings.db_batch_size
            batch_stale = (now - last_flush) >= settings.db_batch_seconds
            if batch_full or batch_stale:
                await db.insert_trades(batch)
                batch.clear()
                last_flush = now
    finally:
        if batch:
            await db.insert_trades(batch)
        await consumer.stop()
        await bus.close()
        await db.close()


def run() -> None:
    try:
        asyncio.run(run_async())
    except KeyboardInterrupt:
        log.info("shutting down")


if __name__ == "__main__":
    run()
