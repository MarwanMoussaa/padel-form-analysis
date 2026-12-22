import type { CameraAngle, PlayerPosition, SessionKind } from './types'

/** Reads a date such as 2026-12-22 as that day here, not as midnight in London. */
export function parseDay(day: string): Date {
  const [year, month, date] = day.split('-').map(Number)
  return new Date(year, month - 1, date)
}

export function toDay(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function formatDay(day: string, style: 'long' | 'short' = 'long'): string {
  return parseDay(day).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: style === 'long' ? 'numeric' : undefined,
  })
}

export const formatShare = (share: number) => `${Math.round(share * 100)}%`

/** 75 becomes 1:15. */
export function formatClock(seconds: number): string {
  const whole = Math.floor(seconds)
  const pad = (n: number) => String(n).padStart(2, '0')
  const hours = Math.floor(whole / 3600)
  const minutes = Math.floor((whole % 3600) / 60)
  return hours ? `${hours}:${pad(minutes)}:${pad(whole % 60)}` : `${minutes}:${pad(whole % 60)}`
}

export function formatBytes(bytes: number): string {
  if (bytes >= 1e9) return `${(bytes / 1e9).toFixed(1)} GB`
  return `${Math.max(bytes / 1e6, 0.1).toFixed(bytes >= 1e7 ? 0 : 1)} MB`
}

export const plural = (count: number, one: string, many = `${one}s`) =>
  `${count} ${count === 1 ? one : many}`

export const KIND_NAMES: Record<SessionKind, string> = {
  training: 'Training clip',
  match: 'Full match',
}

export const CAMERA_NAMES: Record<CameraAngle, string> = {
  back: 'Filmed from the back',
  front: 'Filmed from the front',
  side: 'Filmed from the side',
}

export const POSITION_NAMES: Record<PlayerPosition, string> = {
  near_left: 'Near left',
  near_right: 'Near right',
  far_left: 'Far left',
  far_right: 'Far right',
}
