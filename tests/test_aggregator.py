"""Unit tests for the pure candle-aggregation logic."""

from live_metrics.processor.aggregator import MINUTE_MS, Aggregator


def test_single_minute_builds_ohlcv():
    agg = Aggregator()
    base = 0
    agg.add("btcusdt", 100.0, 1.0, base + 1_000)
    agg.add("btcusdt", 105.0, 2.0, base + 2_000)
    current, closed = agg.add("btcusdt", 95.0, 1.0, base + 3_000)

    assert closed is None
    assert current.open == 100.0
    assert current.high == 105.0
    assert current.low == 95.0
    assert current.close == 95.0
    assert current.volume == 4.0
    assert current.trades == 3


def test_minute_roll_emits_closed_candle():
    agg = Aggregator()
    agg.add("ethusdt", 10.0, 1.0, 1_000)
    current, closed = agg.add("ethusdt", 20.0, 1.0, MINUTE_MS + 1_000)

    assert closed is not None
    assert closed.close == 10.0
    assert current.open == 20.0
    assert current.bucket == MINUTE_MS


def test_vwap_is_volume_weighted():
    agg = Aggregator()
    agg.add("solusdt", 10.0, 1.0, 0)
    current, _ = agg.add("solusdt", 20.0, 3.0, 1_000)
    # (10*1 + 20*3) / (1+3) = 70/4 = 17.5
    assert current.vwap == 17.5


def test_symbols_are_independent():
    agg = Aggregator()
    agg.add("btcusdt", 100.0, 1.0, 0)
    current_eth, _ = agg.add("ethusdt", 50.0, 1.0, 0)
    assert current_eth.open == 50.0
