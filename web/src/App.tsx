import { useEffect, useState } from 'react'
import { CandleChart } from './CandleChart'
import { INDICATORS, type IndicatorId } from './indicators'
import { useLive } from './useLive'

const FALLBACK_SYMBOLS = ['btcusdt', 'ethusdt', 'solusdt', 'bnbusdt']

function fmt(n: number | null, digits = 2): string {
  if (n === null) return '-'
  return n.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

export default function App() {
  const [symbols, setSymbols] = useState<string[]>(FALLBACK_SYMBOLS)
  const [symbol, setSymbol] = useState(FALLBACK_SYMBOLS[0])
  const [indicators, setIndicators] = useState<Record<IndicatorId, boolean>>({
    sma: false,
    ema: true,
    vwap: true,
    rsi: false,
    cvd: true,
    vpin: false,
  })
  const { connected, price, prevPrice, candle, trades } = useLive(symbol)

  const toggle = (id: IndicatorId) => setIndicators((s) => ({ ...s, [id]: !s[id] }))

  useEffect(() => {
    fetch('/api/symbols')
      .then((r) => r.json())
      .then((d: { symbols: string[] }) => d.symbols?.length && setSymbols(d.symbols))
      .catch(() => {})
  }, [])

  const up = prevPrice !== null && price !== null && price >= prevPrice

  return (
    <div className="mx-auto max-w-5xl px-4 py-6">
      <header className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">live-metrics</h1>
          <p className="text-sm text-neutral-400">real-time crypto trades · Binance → Redpanda → Timescale</p>
        </div>
        <span
          className={`flex items-center gap-2 text-xs ${connected ? 'text-emerald-400' : 'text-neutral-500'}`}
        >
          <span className={`h-2 w-2 rounded-full ${connected ? 'bg-emerald-400' : 'bg-neutral-600'}`} />
          {connected ? 'live' : 'connecting'}
        </span>
      </header>

      <nav className="mb-4 flex flex-wrap gap-2">
        {symbols.map((s) => (
          <button
            key={s}
            onClick={() => setSymbol(s)}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
              s === symbol
                ? 'bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/40'
                : 'bg-neutral-800/60 text-neutral-300 hover:bg-neutral-700/60'
            }`}
          >
            {s.toUpperCase()}
          </button>
        ))}
      </nav>

      <section className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat label="Price" value={fmt(price)} accent={up ? 'up' : 'down'} />
        <Stat label="1m VWAP" value={fmt(candle?.vwap ?? null)} />
        <Stat label="1m Volume" value={fmt(candle?.v ?? null, 3)} />
        <Stat label="1m Trades" value={candle ? String(candle.n) : '-'} />
      </section>

      <section className="rounded-xl border border-neutral-800 bg-neutral-900/40 p-3">
        <div className="mb-3 flex flex-wrap gap-2">
          {INDICATORS.map((ind) => {
            const on = indicators[ind.id]
            return (
              <button
                key={ind.id}
                onClick={() => toggle(ind.id)}
                className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  on
                    ? 'bg-neutral-700/60 text-neutral-100 ring-1 ring-neutral-600'
                    : 'bg-neutral-800/40 text-neutral-500 hover:bg-neutral-700/40'
                }`}
              >
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: on ? ind.color : '#3a4250' }}
                />
                {ind.label}
              </button>
            )
          })}
        </div>
        <CandleChart symbol={symbol} liveCandle={candle} enabled={indicators} />
      </section>

      <section className="mt-4 rounded-xl border border-neutral-800 bg-neutral-900/40 p-3">
        <h2 className="mb-2 text-sm font-medium text-neutral-300">Trade tape</h2>
        <div className="font-mono text-xs">
          {trades.length === 0 && <p className="text-neutral-500">waiting for trades…</p>}
          {trades.map((t, i) => (
            <div key={`${t.ts}-${i}`} className="flex justify-between border-b border-neutral-800/60 py-0.5">
              <span className={t.maker ? 'text-rose-400' : 'text-emerald-400'}>{fmt(t.price)}</span>
              <span className="text-neutral-400">{fmt(t.qty, 4)}</span>
              <span className="text-neutral-600">{new Date(t.ts).toLocaleTimeString()}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}

function Stat({ label, value, accent }: { label: string; value: string; accent?: 'up' | 'down' }) {
  const color = accent === 'up' ? 'text-emerald-400' : accent === 'down' ? 'text-rose-400' : 'text-neutral-100'
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/40 px-3 py-2">
      <div className="text-xs text-neutral-500">{label}</div>
      <div className={`mt-0.5 font-mono text-lg ${color}`}>{value}</div>
    </div>
  )
}
