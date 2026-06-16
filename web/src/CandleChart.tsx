import { useEffect, useRef } from 'react'
import {
  CandlestickSeries,
  createChart,
  type CandlestickData,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'
import type { CandleMsg, HistCandle } from './types'

interface Props {
  symbol: string
  liveCandle: CandleMsg | null
}

/** Candlestick chart: loads history on symbol change, then applies live updates. */
export function CandleChart({ symbol, liveCandle }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const seriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null)
  const chartRef = useRef<IChartApi | null>(null)

  // Create the chart once.
  useEffect(() => {
    const el = containerRef.current!
    const chart = createChart(el, {
      autoSize: true,
      layout: { background: { color: 'transparent' }, textColor: '#9aa4b2' },
      grid: {
        vertLines: { color: '#1b2027' },
        horzLines: { color: '#1b2027' },
      },
      timeScale: { timeVisible: true, secondsVisible: false, borderColor: '#1b2027' },
      rightPriceScale: { borderColor: '#1b2027' },
    })
    const series = chart.addSeries(CandlestickSeries, {
      upColor: '#0ecb81',
      downColor: '#f6465d',
      borderVisible: false,
      wickUpColor: '#0ecb81',
      wickDownColor: '#f6465d',
    })
    chartRef.current = chart
    seriesRef.current = series
    return () => {
      chart.remove()
      chartRef.current = null
      seriesRef.current = null
    }
  }, [])

  // Load history whenever the symbol changes.
  useEffect(() => {
    let cancelled = false
    fetch(`/api/candles?symbol=${symbol}&limit=240`)
      .then((r) => r.json())
      .then((rows: HistCandle[]) => {
        if (cancelled || !seriesRef.current) return
        const data: CandlestickData[] = rows.map((r) => ({
          time: r.t as UTCTimestamp,
          open: r.o,
          high: r.h,
          low: r.l,
          close: r.c,
        }))
        seriesRef.current.setData(data)
        chartRef.current?.timeScale().fitContent()
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [symbol])

  // Apply live candle updates (lightweight-charts replaces the bar with the same time).
  useEffect(() => {
    if (!liveCandle || !seriesRef.current) return
    seriesRef.current.update({
      time: liveCandle.t as UTCTimestamp,
      open: liveCandle.o,
      high: liveCandle.h,
      low: liveCandle.l,
      close: liveCandle.c,
    })
  }, [liveCandle])

  return <div ref={containerRef} className="h-[420px] w-full" />
}
