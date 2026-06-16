"""Redis as the real-time fan-out bus: latest-state cache + pub/sub to WebSocket clients."""

from __future__ import annotations

import orjson
import redis.asyncio as redis

from .processor.aggregator import Candle

CHANNEL = "lm:live"
STATS_PREFIX = "lm:stats:"


class RedisBus:
    def __init__(self, client: redis.Redis) -> None:
        self.r = client

    @classmethod
    async def connect(cls, url: str) -> RedisBus:
        return cls(redis.from_url(url, decode_responses=False))

    async def publish_tick(
        self,
        symbol: str,
        price: float,
        qty: float,
        ts: int,
        maker: bool,
        candle: Candle,
    ) -> None:
        payload = {
            "type": "tick",
            "symbol": symbol,
            "price": price,
            "qty": qty,
            "ts": ts,
            "maker": maker,
            "candle": {
                "t": candle.bucket // 1000,  # lightweight-charts wants epoch seconds
                "o": candle.open,
                "h": candle.high,
                "l": candle.low,
                "c": candle.close,
                "v": round(candle.volume, 6),
                "vwap": round(candle.vwap, 6),
                "n": candle.trades,
                "bv": round(candle.buy_volume, 6),
                "sv": round(candle.sell_volume, 6),
            },
        }
        data = orjson.dumps(payload)
        # Cache latest per-symbol snapshot, then broadcast to subscribers.
        await self.r.set(f"{STATS_PREFIX}{symbol}", data)
        await self.r.publish(CHANNEL, data)

    async def snapshot(self) -> list[dict]:
        keys = await self.r.keys(f"{STATS_PREFIX}*")
        if not keys:
            return []
        values = await self.r.mget(keys)
        return [orjson.loads(v) for v in values if v]

    async def close(self) -> None:
        await self.r.aclose()
