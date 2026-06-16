import { useEffect, useRef } from 'react'
import {
  CandlestickSeries,
  LineSeries,
  createChart,
  LineStyle,
  type CandlestickData,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'
import type { CandleMsg, HistCandle, IndicatorBar } from './types'
import { INDICATORS, type IndicatorId } from './indicators'

interface Props {
  symbol: string
  liveCandle: CandleMsg | null
  enabled: Record<IndicatorId, boolean>
}

const MAX_BARS = 1000 // cap the in-memory series so live appends stay bounded

/** Candlestick chart with toggleable indicators (overlays on price, oscillators in panes). */
export function CandleChart({ symbol, liveCandle, enabled }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const candleSeriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null)
  const barsRef = useRef<IndicatorBar[]>([])
  const indSeriesRef = useRef<Map<IndicatorId, ISeriesApi<'Line'>>>(new Map())

  // Recompute every active indicator from the current bar array. Cheap (O(bars) each).
  const applyIndicatorData = () => {
    const bars = barsRef.current
    for (const def of INDICATORS) {
      indSeriesRef.current.get(def.id)?.setData(def.compute(bars))
    }
  }

  // (Re)create indicator series to match the enabled set. Oscillators get consecutive
  // panes below the price pane so toggling one off never leaves an empty gap.
  const rebuildIndicators = () => {
    const chart = chartRef.current
    if (!chart) return
    for (const s of indSeriesRef.current.values()) chart.removeSeries(s)
    indSeriesRef.current.clear()
    for (let i = chart.panes().length - 1; i >= 1; i--) chart.removePane(i)

    let nextPane = 1
    for (const def of INDICATORS) {
      if (!enabled[def.id]) continue
      const paneIndex = def.overlay ? 0 : nextPane++
      const series = chart.addSeries(
        LineSeries,
        { color: def.color, lineWidth: 2, priceLineVisible: false, lastValueVisible: def.overlay },
        paneIndex,
      )
      for (const level of def.guides ?? []) {
        series.createPriceLine({ price: level, color: '#3a4250', lineStyle: LineStyle.Dashed, lineWidth: 1 })
      }
      indSeriesRef.current.set(def.id, series)
    }
    // Give the price pane more height than the oscillator panes.
    chart.panes().forEach((p, i) => p.setStretchFactor(i === 0 ? 3 : 1))
    applyIndicatorData()
  }

  // Create the chart once.
  useEffect(() => {
    const chart = createChart(containerRef.current!, {
      autoSize: true,
      layout: { background: { color: 'transparent' }, textColor: '#9aa4b2' },
      grid: { vertLines: { color: '#1b2027' }, horzLines: { color: '#1b2027' } },
      timeScale: { timeVisible: true, secondsVisible: false, borderColor: '#1b2027' },
      rightPriceScale: { borderColor: '#1b2027' },
    })
    candleSeriesRef.current = chart.addSeries(CandlestickSeries, {
      upColor: '#0ecb81',
      downColor: '#f6465d',
      borderVisible: false,
      wickUpColor: '#0ecb81',
      wickDownColor: '#f6465d',
    })
    chartRef.current = chart
    return () => {
      chart.remove()
      chartRef.current = null
      candleSeriesRef.current = null
      indSeriesRef.current.clear()
    }
  }, [])

  // Load history whenever the symbol changes, then (re)draw indicators from it.
  useEffect(() => {
    let cancelled = false
    fetch(`/api/candles?symbol=${symbol}&limit=240`)
      .then((r) => r.json())
      .then((rows: HistCandle[]) => {
        if (cancelled || !candleSeriesRef.current) return
        const candles: CandlestickData[] = rows.map((r) => ({
          time: r.t as UTCTimestamp,
          open: r.o,
          high: r.h,
          low: r.l,
          close: r.c,
        }))
        candleSeriesRef.current.setData(candles)
        barsRef.current = rows.map((r) => ({ t: r.t, c: r.c, v: r.v, vwap: r.vwap, bv: r.bv, sv: r.sv }))
        chartRef.current?.timeScale().fitContent()
        rebuildIndicators()
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [symbol])

  // Rebuild indicator series when the user toggles which indicators are shown.
  useEffect(() => {
    rebuildIndicators()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled])

  // Apply live candle updates: merge into the bar array and refresh candle + indicators.
  useEffect(() => {
    if (!liveCandle || !candleSeriesRef.current) return
    const m = liveCandle
    candleSeriesRef.current.update({
      time: m.t as UTCTimestamp,
      open: m.o,
      high: m.h,
      low: m.l,
      close: m.c,
    })
    const bars = barsRef.current
    const bar: IndicatorBar = { t: m.t, c: m.c, v: m.v, vwap: m.vwap, bv: m.bv, sv: m.sv }
    const last = bars[bars.length - 1]
    if (last && last.t === bar.t) {
      bars[bars.length - 1] = bar // same minute: replace the in-progress bar
    } else {
      bars.push(bar)
      if (bars.length > MAX_BARS) bars.shift()
    }
    applyIndicatorData()
  }, [liveCandle])

  return <div ref={containerRef} className="h-[460px] w-full" />
}
