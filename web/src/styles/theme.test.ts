import { describe, expect, it } from 'vitest'

const files: Record<string, string> = import.meta.glob(['../**/*.{css,tsx}', '!../**/*.test.tsx'], {
  query: '?raw',
  import: 'default',
  eager: true,
})
const { './theme.css': theme, ...others } = files

/** Every `--name: value;` in the theme, on one line each. */
const tokens = new Map(
  [...theme.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map(([, name, value]) => [name, value]),
)

function hex(value: string, mode: 'light' | 'dark'): string {
  const pair = value.match(/^light-dark\((.+), (.+)\)$/)
  if (pair) return hex(pair[mode === 'light' ? 1 : 2], mode)
  const reference = value.match(/^var\((--[\w-]+)\)$/)
  return reference ? hex(tokens.get(reference[1])!, mode) : value
}

function luminance(color: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const part = parseInt(color.slice(i, i + 2), 16) / 255
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (light + 0.05) / (dark + 0.05)
}

describe('the palette', () => {
  it('is the only place that names colours', () => {
    expect(others['./pages.css']).toContain('var(--ink-soft)')
    const strays = Object.entries(others).flatMap(([file, text]) =>
      [...text.matchAll(/#[\da-f]{3,8}\b|\b(rgb|hsl|oklch)a?\(/gi)].map(
        ([color]) => `${file}: ${color}`,
      ),
    )
    expect(strays).toEqual([])
  })

  // 4.5 is the WCAG AA minimum for text
  const TEXT = [
    ['--ink', '--ground'],
    ['--ink', '--card'],
    ['--ink', '--inset'],
    ['--ink', '--fix-tint'],
    ['--ink-soft', '--ground'],
    ['--ink-soft', '--card'],
    ['--ink-soft', '--inset'],
    ['--ink-soft', '--tint'],
    ['--link', '--ground'],
    ['--link', '--card'],
    ['--on-tint', '--tint'],
    ['--on-tint', '--tint-strong'],
    ['--on-tint', '--tint-hover'],
    ['--on-press', '--press'],
    ['--on-press', '--press-hover'],
    ['--on-press', '--danger'],
    ['--good', '--card'],
    ['--good', '--good-tint'],
    ['--fix', '--fix-tint'],
    ['--on-court', '--panel'],
    ['--on-court', '--stage-floor'],
    ['--on-court-soft', '--panel'],
    ['--ball', '--stage-bar'],
  ]
  // 3 is the minimum for marks and edges that carry meaning
  const MARKS = [
    ['--outline', '--card'],
    ['--now', '--card'],
    ['--then', '--card'],
    ['--fix', '--inset'],
    ['--ball', '--stage-floor'],
    ['--ball', '--stage-wall'],
  ]
  it.each(['light', 'dark'] as const)('stays readable in the %s theme', (mode) => {
    const weak = [...TEXT.map((pair) => [...pair, 4.5]), ...MARKS.map((pair) => [...pair, 3])]
      .map(([front, back, least]) => ({
        pair: `${front} on ${back}`,
        ratio: contrast(
          hex(tokens.get(front as string)!, mode),
          hex(tokens.get(back as string)!, mode),
        ),
        least: least as number,
      }))
      .filter(({ ratio, least }) => !(ratio >= least))
    expect(weak).toEqual([])
  })
})
