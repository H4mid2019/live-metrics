"""Unit tests for the pure candle-aggregation logic."""

from live_metrics.processor.aggregator import MINUTE_MS, Aggregator

# Readable aliases for the is_buyer_maker flag: a maker-buyer means the taker sold.
TAKER_BUY = False
TAKER_SELL = True


def test_single_minute_builds_ohlcv():
    agg = Aggregator()
    base = 0
    agg.add("btcusdt", 100.0, 1.0, base + 1_000, TAKER_BUY)
    agg.add("btcusdt", 105.0, 2.0, base + 2_000, TAKER_BUY)
    current, closed = agg.add("btcusdt", 95.0, 1.0, base + 3_000, TAKER_SELL)

    assert closed is None
    assert current.open == 100.0
    assert current.high == 105.0
    assert current.low == 95.0
    assert current.close == 95.0
    assert current.volume == 4.0
    assert current.trades == 3


def test_minute_roll_emits_closed_candle():
    agg = Aggregator()
    agg.add("ethusdt", 10.0, 1.0, 1_000, TAKER_BUY)
    current, closed = agg.add("ethusdt", 20.0, 1.0, MINUTE_MS + 1_000, TAKER_BUY)

    assert closed is not None
    assert closed.close == 10.0
    assert current.open == 20.0
    assert current.bucket == MINUTE_MS


def test_vwap_is_volume_weighted():
    agg = Aggregator()
    agg.add("solusdt", 10.0, 1.0, 0, TAKER_BUY)
    current, _ = agg.add("solusdt", 20.0, 3.0, 1_000, TAKER_BUY)
    # (10*1 + 20*3) / (1+3) = 70/4 = 17.5
    assert current.vwap == 17.5


def test_symbols_are_independent():
    agg = Aggregator()
    agg.add("btcusdt", 100.0, 1.0, 0, TAKER_BUY)
    current_eth, _ = agg.add("ethusdt", 50.0, 1.0, 0, TAKER_BUY)
    assert current_eth.open == 50.0


def test_buy_sell_volume_split_and_delta():
    agg = Aggregator()
    agg.add("btcusdt", 100.0, 2.0, 0, TAKER_BUY)  # +2 buy
    agg.add("btcusdt", 100.0, 1.0, 1_000, TAKER_SELL)  # +1 sell
    current, _ = agg.add("btcusdt", 100.0, 0.5, 2_000, TAKER_BUY)  # +0.5 buy

    assert current.buy_volume == 2.5
    assert current.sell_volume == 1.0
    assert current.volume == 3.5  # total is unaffected by the split
    assert current.delta == 1.5  # buy - sell, the per-bar CVD increment
