export interface CandleMsg {
  t: number // epoch seconds (minute bucket)
  o: number
  h: number
  l: number
  c: number
  v: number
  vwap: number
  n: number
  bv: number // taker-buy volume
  sv: number // taker-sell volume
}

export interface Tick {
  type: 'tick'
  symbol: string
  price: number
  qty: number
  ts: number // epoch ms
  maker: boolean
  candle: CandleMsg
}

export interface Snapshot {
  type: 'snapshot'
  data: Tick[]
}

// History candle as returned by GET /api/candles
export interface HistCandle {
  t: number
  o: number
  h: number
  l: number
  c: number
  v: number
  vwap: number
  bv: number // taker-buy volume
  sv: number // taker-sell volume
}

// The shared shape used by the indicator math: history rows and live candle ticks
// both satisfy it (open/high/low aren't needed by any indicator we compute).
export type IndicatorBar = Pick<HistCandle, 't' | 'c' | 'v' | 'vwap' | 'bv' | 'sv'>
