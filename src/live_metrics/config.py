"""Central configuration, loaded from environment (prefix ``LM_``) or a ``.env`` file."""

from __future__ import annotations

import json
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="LM_", extra="ignore")

    # --- Binance source ---
    binance_ws_base: str = "wss://stream.binance.com:9443/stream"
    # NoDecode: take env vars verbatim so the validator below handles CSV or JSON;
    # otherwise pydantic-settings eagerly json.loads() the raw string and rejects CSV.
    symbols: Annotated[list[str], NoDecode] = ["btcusdt", "ethusdt", "solusdt", "bnbusdt"]

    # --- Redpanda / Kafka ---
    kafka_bootstrap: str = "localhost:19092"
    trades_topic: str = "trades"
    consumer_group: str = "lm-processor"

    # --- TimescaleDB ---
    pg_dsn: str = "postgresql://lm:lm@localhost:5432/livemetrics"

    # --- Redis ---
    redis_url: str = "redis://localhost:6379/0"

    # --- API ---
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    # --- Tuning ---
    db_batch_size: int = 200
    db_batch_seconds: float = 1.0
    log_level: str = "INFO"

    @field_validator("symbols", "cors_origins", mode="before")
    @classmethod
    def _split_csv(cls, v: object) -> object:
        """Accept either a JSON array or a plain comma-separated string from the env."""
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                return json.loads(v)
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @property
    def symbol_list(self) -> list[str]:
        return [s.lower() for s in self.symbols]


settings = Settings()
