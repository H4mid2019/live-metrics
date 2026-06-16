"""Ingestor: subscribe to Binance combined trade stream, publish normalized trades to Redpanda."""

from __future__ import annotations

import asyncio
import logging

import orjson
import websockets

from ..config import settings
from ..kafka import make_producer
from ..logging_conf import setup_logging

log = logging.getLogger("ingestor")


def stream_url() -> str:
    streams = "/".join(f"{s}@trade" for s in settings.symbol_list)
    return f"{settings.binance_ws_base}?streams={streams}"


def _normalize(data: dict) -> dict | None:
    """Map a Binance trade event to our compact wire format (None if not a trade)."""
    if data.get("e") != "trade":
        return None
    return {
        "symbol": data["s"].lower(),
        "price": data["p"],  # kept as string; parsed downstream to avoid float drift on the wire
        "qty": data["q"],
        "trade_id": data["t"],
        "ts": data["T"],
        "is_buyer_maker": data["m"],
    }


async def run_async() -> None:
    setup_logging()
    producer = make_producer()
    await producer.start()
    url = stream_url()
    log.info(
        "publishing %d symbols to topic '%s'", len(settings.symbol_list), settings.trades_topic
    )

    try:
        # websockets' connect() is an async iterator that transparently reconnects.
        async for ws in websockets.connect(url, ping_interval=20, ping_timeout=20, max_queue=2048):
            log.info("connected to %s", url)
            try:
                async for raw in ws:
                    msg = orjson.loads(raw)
                    data = msg.get("data", msg)  # combined stream wraps payloads under "data"
                    rec = _normalize(data)
                    if rec is None:
                        continue
                    await producer.send(
                        settings.trades_topic,
                        orjson.dumps(rec),
                        key=rec["symbol"].encode(),  # key by symbol -> per-symbol ordering
                    )
            except websockets.ConnectionClosed:
                log.warning("connection closed; reconnecting")
                continue
    finally:
        await producer.stop()


def run() -> None:
    try:
        asyncio.run(run_async())
    except KeyboardInterrupt:
        log.info("shutting down")


if __name__ == "__main__":
    run()
