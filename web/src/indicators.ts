import type { LineData, UTCTimestamp } from 'lightweight-charts'
import type { IndicatorBar } from './types'

export type IndicatorId = 'sma' | 'ema' | 'vwap' | 'rsi' | 'cvd' | 'vpin'

export interface IndicatorDef {
  id: IndicatorId
  label: string
  color: string
  /** true => drawn over the price pane; false => its own oscillator pane below. */
  overlay: boolean
  /** Optional horizontal reference levels (e.g. RSI 30/70). */
  guides?: number[]
  compute: (bars: IndicatorBar[]) => LineData<UTCTimestamp>[]
}

// Indicator math over the candle series. Each returns LineData aligned to candle
// times, skipping the leading bars until there's enough history to compute a value.

type Line = LineData<UTCTimestamp>[]

const at = (bar: IndicatorBar, value: number): LineData<UTCTimestamp> => ({
  time: bar.t as UTCTimestamp,
  value,
})

/** Simple moving average of close over `period` bars. */
export function sma(bars: IndicatorBar[], period: number): Line {
  const out: Line = []
  let sum = 0
  for (let i = 0; i < bars.length; i++) {
    sum += bars[i].c
    if (i >= period) sum -= bars[i - period].c
    if (i >= period - 1) out.push(at(bars[i], sum / period))
  }
  return out
}

/** Exponential moving average of close, seeded with the first `period`-bar SMA. */
export function ema(bars: IndicatorBar[], period: number): Line {
  if (bars.length < period) return []
  const out: Line = []
  const k = 2 / (period + 1)
  let seed = 0
  for (let i = 0; i < period; i++) seed += bars[i].c
  let prev = seed / period
  out.push(at(bars[period - 1], prev))
  for (let i = period; i < bars.length; i++) {
    prev = bars[i].c * k + prev * (1 - k)
    out.push(at(bars[i], prev))
  }
  return out
}

/** Wilder's RSI of close over `period` bars; values in [0, 100]. */
export function rsi(bars: IndicatorBar[], period = 14): Line {
  if (bars.length <= period) return []
  const out: Line = []
  let gain = 0
  let loss = 0
  for (let i = 1; i <= period; i++) {
    const d = bars[i].c - bars[i - 1].c
    if (d >= 0) gain += d
    else loss -= d
  }
  let avgGain = gain / period
  let avgLoss = loss / period
  const rsiValue = () => (avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss))
  out.push(at(bars[period], rsiValue()))
  for (let i = period + 1; i < bars.length; i++) {
    const d = bars[i].c - bars[i - 1].c
    avgGain = (avgGain * (period - 1) + (d > 0 ? d : 0)) / period
    avgLoss = (avgLoss * (period - 1) + (d < 0 ? -d : 0)) / period
    out.push(at(bars[i], rsiValue()))
  }
  return out
}

/**
 * Session VWAP: cumulative quote volume / cumulative volume across the loaded window.
 * Each bar's quote volume is reconstructed as vwap * volume (what the backend summed).
 */
export function vwapSession(bars: IndicatorBar[]): Line {
  const out: Line = []
  let quote = 0
  let vol = 0
  for (const bar of bars) {
    quote += bar.vwap * bar.v
    vol += bar.v
    if (vol > 0) out.push(at(bar, quote / vol))
  }
  return out
}

/** Cumulative Volume Delta: running sum of (taker-buy - taker-sell) volume. */
export function cvd(bars: IndicatorBar[]): Line {
  const out: Line = []
  let cum = 0
  for (const bar of bars) {
    cum += bar.bv - bar.sv
    out.push(at(bar, cum))
  }
  return out
}

/**
 * Rolling order-flow imbalance over `window` bars: sum(|buy - sell|) / sum(buy + sell),
 * in [0, 1]. A bar-bucketed proxy for VPIN (true VPIN uses equal-volume buckets);
 * higher means more one-sided, informed-looking flow.
 */
export function vpin(bars: IndicatorBar[], window = 20): Line {
  if (bars.length < window) return []
  const out: Line = []
  let imbalance = 0
  let total = 0
  for (let i = 0; i < bars.length; i++) {
    imbalance += Math.abs(bars[i].bv - bars[i].sv)
    total += bars[i].bv + bars[i].sv
    if (i >= window) {
      imbalance -= Math.abs(bars[i - window].bv - bars[i - window].sv)
      total -= bars[i - window].bv + bars[i - window].sv
    }
    if (i >= window - 1 && total > 0) out.push(at(bars[i], imbalance / total))
  }
  return out
}

/** Registry consumed by the chart (to draw) and the UI (to render toggles), in display order. */
export const INDICATORS: IndicatorDef[] = [
  { id: 'sma', label: 'SMA 20', color: '#f0b90b', overlay: true, compute: (b) => sma(b, 20) },
  { id: 'ema', label: 'EMA 20', color: '#4f9dff', overlay: true, compute: (b) => ema(b, 20) },
  { id: 'vwap', label: 'VWAP', color: '#c084fc', overlay: true, compute: vwapSession },
  { id: 'rsi', label: 'RSI 14', color: '#38bdf8', overlay: false, guides: [30, 70], compute: (b) => rsi(b, 14) },
  { id: 'cvd', label: 'CVD', color: '#0ecb81', overlay: false, guides: [0], compute: cvd },
  { id: 'vpin', label: 'VPIN 20', color: '#f6465d', overlay: false, compute: (b) => vpin(b, 20) },
]
