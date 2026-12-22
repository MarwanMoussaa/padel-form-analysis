import { describe, expect, it, vi } from 'vitest'
import { elbow, fix, shot, track } from '../testing/data'
import { ApiError, createApi } from './api'
import { CHANGE_GROUPS, CHANGE_NAMES, compareMeasurements, shareBySession } from './compare'
import { formatClock, parseDay, toDay } from './format'
import { axisFor, formatRange, formatValue, rangeStatus } from './measures'
import { alignTo, ballTrail, momentAt, playerCrop, trackRange } from './pose'
import { bestShot, clearestExample, shareInRange, shotTypesIn } from './shots'

describe('measurements', () => {
  it('reads naturally', () => {
    expect(formatValue('contact_height', -26)).toBe('−26 cm')
    expect(formatValue('ball_height', 1.053)).toBe('1.05 m')
    expect(formatValue('ball_direction', -12.4)).toBe('12° left')
    expect(formatValue('ball_direction', 0.3)).toBe('Straight')
    expect(formatRange('elbow_angle', 140, 170)).toBe('140 to 170°')
    expect(formatRange('ball_direction', null, null)).toBeNull()
  })

  it('counts the edges of the range as good and never judges unclear values', () => {
    expect(rangeStatus(elbow(140))).toBe('good')
    expect(rangeStatus(elbow(139))).toBe('off')
    expect(rangeStatus(elbow(10, 'not_sure'))).toBe('not_sure')
    expect(rangeStatus({ ...elbow(10), low: null, high: null })).toBe('no_target')
  })

  it('keeps small differences small on the axis', () => {
    const [low, high] = axisFor('elbow_angle', [150, 151, null])
    expect(high - low).toBe(50)
    expect(low).toBeLessThan(150)
  })
})

describe('comparing two shots', () => {
  it('lists every kind of change in one group', () => {
    const grouped = CHANGE_GROUPS.flatMap(({ changes }) => changes)
    expect(grouped.sort()).toEqual(Object.keys(CHANGE_NAMES).sort())
  })

  it.each([
    [130, 150, 'now_good'],
    [150, 160, 'still_good'],
    [110, 130, 'closer'],
    [130, 180, 'same'],
    [130, 129, 'same'],
    [130, 120, 'further'],
    [150, 130, 'now_off'],
  ])('%i then %i is %s', (then, now, change) => {
    expect(compareMeasurements(elbow(then), elbow(now))).toBe(change)
  })

  it('makes no claim when either side is unclear', () => {
    expect(compareMeasurements(elbow(130, 'not_sure'), elbow(150))).toBe('not_sure')
  })

  it('adds up the share in range per session', () => {
    const point = { session_id: 'a', recorded_on: '2026-01-01', average: 1, shots: 4 }
    const shares = shareBySession({
      is_sample: false,
      shot_types: [],
      shot_type: 'bandeja',
      sessions: [],
      measures: [
        { key: 'elbow_angle', points: [{ ...point, low: 1, high: 2, in_range: 1 }] },
        { key: 'knee_angle', points: [{ ...point, low: 1, high: 2, in_range: 3 }] },
        { key: 'ball_direction', points: [{ ...point, low: null, high: null, in_range: null }] },
      ],
    })
    expect(shares).toEqual(new Map([['a', 0.5]]))
  })
})

describe('shots', () => {
  const shots = [shot(1, 100), shot(2, 150), shot(3, 135), shot(4, 90, 'smash')]

  it('finds the best shot of a type', () => {
    expect(bestShot(shots, 'bandeja')?.number).toBe(2)
    expect(bestShot(shots, 'serve')).toBeUndefined()
  })

  it('shows a fix on the shot furthest from the range', () => {
    expect(clearestExample(fix('Straighten your arm', [1, 3]), shots)).toBe(1)
  })

  it('ignores unclear values in the share', () => {
    const measurements = [elbow(150), elbow(100), elbow(10, 'not_sure')]
    expect(shareInRange([{ ...shots[0], measurements }])).toBe(0.5)
    expect(shareInRange([{ ...shots[0], measurements: [elbow(10, 'not_sure')] }])).toBeNull()
  })

  it('lists types by how often they occur', () => {
    expect(shotTypesIn(shots).map(({ type, count }) => [type, count])).toEqual([
      ['bandeja', 3],
      ['smash', 1],
    ])
  })
})

describe('the skeleton', () => {
  it('runs from before to after contact', () => {
    expect(trackRange(track())).toEqual([-0.1, 0.1])
  })

  it('blends between frames and is exact at contact', () => {
    expect(momentAt(track(), 0).ball).toEqual([0.7, 0.3])
    expect(momentAt(track(), 0.05).ball![0]).toBeCloseTo(0.6)
    expect(momentAt(track(), 99).ball).toEqual([0.5, 0.2])
  })

  it('leaves out what the camera did not see', () => {
    const seen = track()
    seen.frames[1] = { pose: null, ball: null }
    expect(momentAt(seen, 0)).toEqual({ joints: null, ball: null })
    const unclear = track()
    unclear.frames[1].pose![3][2] = 0.1
    const { joints } = momentAt(unclear, 0)
    expect(joints![3]).toBeNull()
    expect(joints![4]).not.toBeNull()
  })

  it('draws the ball path only up to now', () => {
    expect(ballTrail(track(), 0)).toHaveLength(2)
  })

  it('frames the player and the ball at contact, inside the picture', () => {
    const crop = playerCrop(track(0.5), 16 / 9, 4 / 3)
    expect(crop.x).toBeLessThanOrEqual(0.5)
    expect(crop.x).toBeGreaterThanOrEqual(0)
    expect(crop.x + crop.width).toBeGreaterThanOrEqual(0.7)
    expect(crop.y + crop.height).toBeLessThanOrEqual(1)
  })

  it.each([
    ['a player across the whole picture', track(0)],
    ['no player at all', { ...track(), frames: [{ pose: null, ball: null }], contact_frame: 0 }],
  ])('never distorts the video, with %s', (_, seen) => {
    for (const aspect of [3 / 4, 4 / 3]) {
      const crop = playerCrop(seen, 16 / 9, aspect)
      expect((crop.width * (16 / 9)) / crop.height).toBeCloseTo(aspect)
      expect(crop.x).toBeLessThanOrEqual(0)
      expect(crop.x + crop.width).toBeGreaterThanOrEqual(0.7)
    }
  })

  it('lays one body over another', () => {
    const [target, source] = [track(0.6), track(0.1)]
    const move = alignTo(target, source, 16 / 9, 16 / 9)!
    const [x, y] = move([0.1, 0.5])
    expect(x).toBeCloseTo(0.6)
    expect(y).toBeCloseTo(0.5)
  })
})

describe('dates and times', () => {
  it('keeps a date on the same day in every time zone', () => {
    expect(toDay(parseDay('2026-03-01'))).toBe('2026-03-01')
  })

  it('shows hours only when needed', () => {
    expect(formatClock(75.9)).toBe('1:15')
    expect(formatClock(3725)).toBe('1:02:05')
  })
})

describe('the API client', () => {
  const answer = (body: BodyInit, status: number) =>
    createApi('', vi.fn().mockResolvedValue(new Response(body, { status })))

  it('passes on the reason the server gives', async () => {
    const api = answer(JSON.stringify({ detail: 'This session does not exist' }), 404)
    await expect(api.session('x')).rejects.toEqual(new ApiError(404, 'This session does not exist'))
  })

  it('explains when the backend is not running', async () => {
    await expect(answer('', 500).sessions()).rejects.toThrow(/Start the backend/)
    const offline = createApi('', vi.fn().mockRejectedValue(new TypeError('failed')))
    await expect(offline.sessions()).rejects.toThrow(/Start the backend/)
  })
})
