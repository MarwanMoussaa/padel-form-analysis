import { useEffect, useState } from 'react'

export interface Playback {
  /** Seconds from contact. */
  t: number
  range: [number, number]
  playing: boolean
  rate: number
  toggle: () => void
  /** Jump to a moment and pause there. */
  seek: (t: number) => void
  setRate: (rate: number) => void
}

/** One clock for a shot, or for two shots lined up at contact. Starts paused at contact. */
export function usePlayback([start, end]: [number, number]): Playback {
  const [t, setT] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [rate, setRate] = useState(0.25)

  useEffect(() => {
    if (!playing) return
    let last = performance.now()
    let frame = requestAnimationFrame(function tick(now) {
      const passed = ((now - last) / 1000) * rate
      last = now
      setT((current) => (current + passed > end ? start : current + passed))
      frame = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(frame)
  }, [playing, rate, start, end])

  return {
    t: Math.min(Math.max(t, start), end),
    range: [start, end],
    playing,
    rate,
    toggle: () => setPlaying((current) => !current),
    seek: (next) => {
      setPlaying(false)
      setT(next)
    },
    setRate,
  }
}
