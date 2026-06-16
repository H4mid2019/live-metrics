export interface CandleMsg {
  t: number // epoch seconds (minute bucket)
  o: number
  h: number
  l: number
  c: number
  v: number
  vwap: number
  n: number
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
}
