"""In-memory rolling 1-minute OHLCV candle builder. Pure logic, no I/O."""

from __future__ import annotations

from dataclasses import dataclass

MINUTE_MS = 60_000


@dataclass
class Candle:
    symbol: str
    bucket: int  # epoch ms at the start of the minute
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    trades: int = 0
    quote_volume: float = 0.0  # sum(price * qty), used for VWAP
    buy_volume: float = 0.0  # taker-buy volume (aggressor bought)
    sell_volume: float = 0.0  # taker-sell volume (aggressor sold)

    def update(self, price: float, qty: float, maker: bool) -> None:
        self.high = max(self.high, price)
        self.low = min(self.low, price)
        self.close = price
        self.volume += qty
        self.quote_volume += price * qty
        self.trades += 1
        # On Binance, is_buyer_maker=True means the buyer sat on the book, so the
        # aggressor (taker) was the seller -> sell-side volume, and vice versa.
        if maker:
            self.sell_volume += qty
        else:
            self.buy_volume += qty

    @property
    def vwap(self) -> float:
        return self.quote_volume / self.volume if self.volume else self.close

    @property
    def delta(self) -> float:
        """Signed volume (taker buy - taker sell); the per-bar building block of CVD."""
        return self.buy_volume - self.sell_volume


class Aggregator:
    """Tracks the current open candle per symbol and emits a closed candle on minute roll."""

    def __init__(self) -> None:
        self._current: dict[str, Candle] = {}

    def add(
        self, symbol: str, price: float, qty: float, ts: int, maker: bool
    ) -> tuple[Candle, Candle | None]:
        """Returns (current_candle, just_closed_candle_or_None)."""
        bucket = (ts // MINUTE_MS) * MINUTE_MS
        current = self._current.get(symbol)
        closed: Candle | None = None

        if current is None or bucket > current.bucket:
            if current is not None and bucket > current.bucket:
                closed = current
            current = Candle(symbol, bucket, price, price, price, price)
            self._current[symbol] = current

        current.update(price, qty, maker)
        return current, closed
