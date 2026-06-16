"""FastAPI app: REST history/stats endpoints + a WebSocket that streams live trade updates."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import orjson
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from ..config import settings
from ..db import Database
from ..logging_conf import setup_logging
from ..redis_bus import CHANNEL, RedisBus

log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    app.state.db = await Database.connect(settings.pg_dsn)
    app.state.bus = await RedisBus.connect(settings.redis_url)
    log.info("api ready on %s:%s", settings.api_host, settings.api_port)
    yield
    await app.state.db.close()
    await app.state.bus.close()


app = FastAPI(
    title="live-metrics API",
    version="0.1.0",
    default_response_class=ORJSONResponse,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict:
    return {"ok": True}


@app.get("/api/symbols")
async def symbols() -> dict:
    return {"symbols": settings.symbol_list}


@app.get("/api/candles")
async def candles(symbol: str, limit: int = Query(240, le=1000)) -> list[dict]:
    return await app.state.db.candles(symbol.lower(), limit)


@app.get("/api/trades")
async def trades(symbol: str, limit: int = Query(50, le=500)) -> list[dict]:
    return await app.state.db.recent_trades(symbol.lower(), limit)


@app.get("/api/stats")
async def stats() -> list[dict]:
    return await app.state.bus.snapshot()


@app.websocket("/ws")
async def ws(websocket: WebSocket, symbol: str | None = Query(None)) -> None:
    await websocket.accept()
    bus: RedisBus = websocket.app.state.bus
    want = symbol.lower() if symbol else None

    # 1) Initial snapshot so the client renders immediately.
    snapshot = await bus.snapshot()
    await websocket.send_text(orjson.dumps({"type": "snapshot", "data": snapshot}).decode())

    # 2) Live fan-out from Redis pub/sub.
    pubsub = bus.r.pubsub()
    await pubsub.subscribe(CHANNEL)
    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            data: bytes = message["data"]
            if want and orjson.loads(data).get("symbol") != want:
                continue
            await websocket.send_text(data.decode())
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(CHANNEL)
        await pubsub.aclose()


def run() -> None:
    import uvicorn

    uvicorn.run(
        "live_metrics.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    run()
