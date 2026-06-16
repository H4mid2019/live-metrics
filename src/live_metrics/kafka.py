"""Factories for the aiokafka producer/consumer, pre-tuned for the trade stream."""

from __future__ import annotations

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from .config import settings


def make_producer() -> AIOKafkaProducer:
    return AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap,
        acks="all",
        enable_idempotence=True,
        compression_type="lz4",
        linger_ms=20,  # small batching window for throughput
    )


def make_consumer() -> AIOKafkaConsumer:
    return AIOKafkaConsumer(
        settings.trades_topic,
        bootstrap_servers=settings.kafka_bootstrap,
        group_id=settings.consumer_group,
        enable_auto_commit=True,
        auto_offset_reset="latest",
    )
