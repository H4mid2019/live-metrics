import { useEffect, useRef, useState } from 'react'
import type { CandleMsg, Snapshot, Tick } from './types'

export interface LiveState {
  connected: boolean
  price: number | null
  prevPrice: number | null
  candle: CandleMsg | null
  trades: Tick[]
}

/**
 * Opens a WebSocket to the API for one symbol and exposes the latest price,
 * the in-progress candle, and a rolling trade tape. Reconnects on drop.
 */
export function useLive(symbol: string): LiveState {
  const [state, setState] = useState<LiveState>({
    connected: false,
    price: null,
    prevPrice: null,
    candle: null,
    trades: [],
  })
  const priceRef = useRef<number | null>(null)

  useEffect(() => {
    priceRef.current = null
    setState({ connected: false, price: null, prevPrice: null, candle: null, trades: [] })

    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${proto}://${location.host}/ws?symbol=${symbol}`)
    let alive = true

    ws.onopen = () => alive && setState((s) => ({ ...s, connected: true }))
    ws.onclose = () => alive && setState((s) => ({ ...s, connected: false }))

    ws.onmessage = (ev) => {
      const msg: Tick | Snapshot = JSON.parse(ev.data)
      if (msg.type === 'tick') {
        const prev = priceRef.current
        priceRef.current = msg.price
        setState((s) => ({
          ...s,
          price: msg.price,
          prevPrice: prev,
          candle: msg.candle,
          trades: [msg, ...s.trades].slice(0, 30),
        }))
      } else if (msg.type === 'snapshot') {
        const mine = msg.data.find((t) => t.symbol === symbol)
        if (mine) {
          priceRef.current = mine.price
          setState((s) => ({ ...s, price: mine.price, candle: mine.candle }))
        }
      }
    }

    return () => {
      alive = false
      ws.close()
    }
  }, [symbol])

  return state
}
