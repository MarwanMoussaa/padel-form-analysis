import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import { routes } from '../App'
import type { SessionDetail } from '../core/types'
import { elbow, fix, session, shot } from '../testing/data'

function open(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const { container } = render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { router, container, user: userEvent.setup() }
}

function serve(
  detail: SessionDetail,
  shots = detail.shots.map((s) => shot(s.number, 100, s.type)),
) {
  vi.spyOn(api, 'sessions').mockResolvedValue([detail])
  vi.spyOn(api, 'session').mockResolvedValue(detail)
  vi.spyOn(api, 'shot').mockImplementation(async (_, number) =>
    shots.find((s) => s.number === number)!,
  )
}

const video = {
  name: 'a.mp4',
  size_bytes: 5e6,
  width: 1920,
  height: 1080,
  fps: 30,
  duration_s: 9,
}

afterEach(() => vi.restoreAllMocks())

describe('the welcome page', () => {
  it('offers the ways into the app and shows no results', async () => {
    serve(session({ shots: [shot(1, 100)], fixes: [fix('Turn more', [1])] }))
    open('/')
    const options = await screen.findByRole('navigation', { name: 'What would you like to do?' })
    expect(
      within(options)
        .getAllByRole('link')
        .map((link) => link.getAttribute('href')),
    ).toEqual(['/new', '/sessions', '/history', '/compare'])
    await waitFor(() => expect(api.sessions).toHaveBeenCalled())
    expect(api.session).not.toHaveBeenCalled()
    expect(screen.queryByText('Tuesday drills')).not.toBeInTheDocument()
    // The options are the menu here
    expect(screen.queryByRole('navigation', { name: 'Main' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /sample data/ })).not.toBeInTheDocument()
  })

  it('can load samples for a new player, and then opens the list', async () => {
    const list = vi.spyOn(api, 'sessions').mockResolvedValue([])
    const load = vi.spyOn(api, 'loadSamples').mockImplementation(async () => {
      list.mockResolvedValue([session({ title: 'Sample match', is_sample: true })])
    })
    const { user, router } = open('/')
    await user.click(await screen.findByRole('button', { name: /sample data/ }))
    expect(load).toHaveBeenCalledOnce()
    expect(await screen.findByRole('link', { name: /Sample match/ })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/sessions')
  })
})

describe('your videos', () => {
  it('lists every video with what to expect from it', async () => {
    vi.spyOn(api, 'sessions').mockResolvedValue([
      session({ id: 'a', title: 'Mine', shots: [shot(1, 100)], fixes: [fix('Turn more', [1])] }),
      session({ id: 'b', title: 'New one', status: 'queued' }),
    ])
    open('/sessions')
    expect(await screen.findByRole('link', { name: /Mine.*1 shot.*1 fix/ })).toHaveAttribute(
      'href',
      '/sessions/a',
    )
    expect(screen.getByRole('link', { name: /New one.*Waiting/ })).toBeInTheDocument()
  })
})

describe('a report', () => {
  it('lists every fix in order, keeps unsure ones apart, and shows an example of each', async () => {
    serve(
      session({
        shots: [shot(1, 100), shot(2, 130), shot(3, 90, 'smash')],
        fixes: [
          fix('First', [1, 2]),
          fix('Second', [3], { shot_type: 'smash' }),
          fix('Maybe', [2], { certainty: 'not_sure', measure: 'contact_in_front' }),
        ],
      }),
    )
    const { user } = open('/sessions/s1')
    const [sure, unsure] = (await screen.findAllByRole('list')).filter((list) =>
      list.classList.contains('fixes'),
    )
    expect(
      within(sure)
        .getAllByRole('button')
        .map((b) => b.textContent),
    ).toEqual(['FirstBandeja, 2 of 2 shots', 'SecondSmash, 1 of 1 shot'])
    expect(unsure.closest('details')).not.toHaveAttribute('open')
    expect(unsure).toHaveTextContent('Maybe')
    expect(screen.getByText('Why: First')).toBeInTheDocument()

    await user.click(within(sure).getByRole('button', { name: /Second/ }))
    expect(screen.queryByText('Why: First')).not.toBeInTheDocument()
    expect(screen.getByText(/^Shot 3, smash/)).toBeInTheDocument()
  })

  it('keeps the open list and fix in the address, so going back returns to them', async () => {
    serve(
      session({
        shots: [shot(1, 100), shot(2, 130), shot(3, 90, 'smash')],
        fixes: [fix('First', [1, 2]), fix('Second', [3], { shot_type: 'smash' })],
      }),
    )
    const { user, router } = open('/sessions/s1?fix=2')
    expect(await screen.findByText('Why: Second')).toBeInTheDocument()
    expect(screen.getByText(/^Shot 3, smash/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Second/ }))
    expect(screen.queryByText('Why: Second')).not.toBeInTheDocument()
    expect(screen.getByText(/^Shot 3, smash/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Previous shot' }))
    await user.click(screen.getByRole('radio', { name: /Shots/ }))
    await user.click(screen.getByRole('link', { name: /Smash/ }))
    expect(await screen.findByRole('heading', { name: 'Smash, shot 3' })).toBeInTheDocument()
    await router.navigate(-1)
    expect(await screen.findByRole('heading', { name: 'All 3 shots' })).toBeInTheDocument()
    expect(screen.getByText(/^Shot 2, bandeja/)).toBeInTheDocument()
  })

  it('never says there is nothing to fix while a fix is unsure', async () => {
    const unsure = fix('Turn more', [1, 2], { certainty: 'not_sure' })
    const report = session({ shots: [shot(1, 100), shot(2, 110)], fixes: [unsure] })
    serve(report)
    open('/sessions/s1')
    expect((await screen.findByText('Not sure (1)')).closest('details')).toHaveAttribute('open')
    expect(screen.getByText('How: Turn more')).toBeInTheDocument()
    expect(screen.queryByText(/Nothing to fix/)).not.toBeInTheDocument()
  })

  it('opens only the measurements that are out of range', async () => {
    const low = shot(1, 100)
    low.measurements.push({ ...elbow(80), key: 'shoulder_turn', low: 60, high: null })
    serve(session({ shots: [low] }))
    open('/sessions/s1/shots/1')
    const line = (name: string) => screen.getByText(name).closest('details')
    await screen.findByRole('heading', { name: 'Body' })
    expect(line('Elbow angle')).toHaveAttribute('open')
    expect(line('Shoulder turn')).not.toHaveAttribute('open')
  })

  it('still shows movement when no shots were found', async () => {
    serve(session({ focus: 'movement', movement: { distance_m: 1380, net_share: 0.44 } }))
    open('/sessions/s1')
    expect(await screen.findByText('1.38 km')).toBeInTheDocument()
    expect(screen.getByText('44%')).toBeInTheDocument()
  })

  it('says plainly when a video is saved but cannot be analysed yet', async () => {
    serve(
      session({
        status: 'queued',
        video,
      }),
    )
    open('/sessions/s1')
    expect(await screen.findByText(/there is no report yet/)).toBeInTheDocument()
    expect(screen.getByText(/Film at 60 next time/)).toBeInTheDocument()
  })

  it('draws the lines for the frame that the video shows, not for the clock', async () => {
    let appeared: VideoFrameRequestCallback
    Object.assign(HTMLVideoElement.prototype, {
      requestVideoFrameCallback: (callback: VideoFrameRequestCallback) => {
        appeared = callback
        return 1
      },
      cancelVideoFrameCallback: () => {},
    })
    serve(session({ shots: [shot(1, 100)], video }))
    const { container } = open('/sessions/s1/shots/1')
    const ball = () => container.querySelector('.ball')?.getAttribute('d')
    await waitFor(() => expect(container.querySelector('.stage video')).toHaveAttribute('src'))
    const atContact = ball()
    // Contact is at 10 seconds, and the track has 10 frames a second
    act(() => appeared(0, { mediaTime: 10.1 } as VideoFrameCallbackMetadata))
    expect(ball()).not.toBe(atContact)
    act(() => appeared(0, { mediaTime: 10 } as VideoFrameCallbackMetadata))
    expect(ball()).toBe(atContact)
  })

  it.each([
    [video, /2022 professional final/],
    [null, /Made up/],
  ])('says where a sample comes from', async (footage, text) => {
    serve(session({ is_sample: true, shots: [shot(1, 100)], video: footage }))
    open('/sessions/s1')
    expect(await screen.findByText(text)).toBeInTheDocument()
  })

  it('deletes only after a second click', async () => {
    serve(session({ shots: [shot(1, 100)] }))
    const remove = vi.spyOn(api, 'deleteSession').mockResolvedValue()
    const { user, router } = open('/sessions/s1')
    await user.click(await screen.findByRole('button', { name: 'Delete this video' }))
    expect(remove).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Delete video' }))
    expect(remove).toHaveBeenCalledWith('s1')
    await vi.waitFor(() => expect(router.state.location.pathname).toBe('/sessions'))
  })
})

describe('adding a video', () => {
  const clip = new File(['video'], 'drill.mp4', {
    type: 'video/mp4',
    lastModified: new Date(2026, 10, 5, 23, 30).getTime(),
  })

  async function fill(user: ReturnType<typeof userEvent.setup>) {
    await user.upload(screen.getByLabelText(/Choose a video/), clip)
    await next(user)
    await user.click(await screen.findByRole('radio', { name: 'Near right' }))
    await user.click(screen.getByRole('radio', { name: 'Left' }))
    await user.type(screen.getByLabelText(/Your height/), '178')
    await next(user)
    await screen.findByRole('button', { name: 'Upload video' })
  }
  const next = (user: ReturnType<typeof userEvent.setup>) =>
    user.click(screen.getByRole('button', { name: 'Next' }))

  it('asks for what is missing, then sends the details and the video', async () => {
    const create = vi.spyOn(api, 'createSession').mockResolvedValue(session({ id: 'new' }))
    const send = vi.spyOn(api, 'uploadVideo').mockResolvedValue(session({ id: 'new' }))
    serve(session({ id: 'new', status: 'queued' }))
    const { user, router } = open('/new')
    expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
    expect(screen.getByText('Still needed: a video')).toBeInTheDocument()
    await fill(user)
    const submit = screen.getByRole('button', { name: 'Upload video' })
    await user.click(screen.getByRole('radio', { name: /Certain shots/ }))
    expect(submit).toBeDisabled()
    expect(screen.getByText('Still needed: at least one shot')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Víbora' }))
    await user.click(submit)

    expect(create).toHaveBeenCalledWith({
      title: 'Training, 5 Nov 2026',
      recorded_on: '2026-11-05',
      kind: 'training',
      camera_angle: 'back',
      player_position: 'near_right',
      handedness: 'left',
      height_cm: 178,
      focus: 'shots',
      shot_types: ['vibora'],
    })
    expect(send.mock.calls[0].slice(0, 3)).toEqual(['new', clip, 'drill.mp4'])
    await vi.waitFor(() => expect(router.state.location.pathname).toBe('/sessions/new'))
  })

  it('keeps the video and the answers when going back a step', async () => {
    const { user, router } = open('/new')
    await fill(user)
    await user.click(screen.getByRole('button', { name: 'Back' }))
    expect(await screen.findByRole('radio', { name: 'Near right' })).toBeChecked()
    await act(() => router.navigate(-1))
    expect(await screen.findByText('drill.mp4')).toBeInTheDocument()
  })

  it.each(['3', '0', 'x'])('starts at the first step without a video, not at %s', async (step) => {
    const { router } = open(`/new?step=${step}`)
    expect(await screen.findByLabelText(/Choose a video/)).toBeInTheDocument()
    expect(router.state.location.search).toBe('?step=1')
  })

  it('removes the empty session when the upload fails, and lets the player retry', async () => {
    vi.spyOn(api, 'createSession').mockResolvedValue(session({ id: 'new' }))
    vi.spyOn(api, 'uploadVideo').mockRejectedValue(new Error('Not enough disk space'))
    const undo = vi.spyOn(api, 'deleteSession').mockResolvedValue()
    const { user } = open('/new')
    await fill(user)
    await user.click(screen.getByRole('button', { name: 'Upload video' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Not enough disk space')
    expect(undo).toHaveBeenCalledWith('new')
    expect(screen.getByRole('button', { name: 'Upload video' })).toBeEnabled()
  })
})

describe('compare', () => {
  it('starts with the oldest and newest session, at the best shot of each', async () => {
    const old = session({
      id: 'old',
      recorded_on: '2026-10-01',
      shots: [shot(1, 100), shot(2, 150)],
    })
    const recent = session({ id: 'recent', recorded_on: '2026-12-01', shots: [shot(7, 160)] })
    vi.spyOn(api, 'history').mockResolvedValue({
      is_sample: false,
      shot_types: [{ type: 'bandeja', sessions: 2, shots: 3 }],
      shot_type: 'bandeja',
      sessions: [old, recent].map(({ id, title, recorded_on, shots }) => ({
        id,
        title,
        recorded_on,
        shots: shots.length,
      })),
      measures: [],
    })
    vi.spyOn(api, 'session').mockImplementation(async (id) => (id === 'old' ? old : recent))
    const loaded = vi
      .spyOn(api, 'shot')
      .mockImplementation(async (id, number) =>
        id === 'old' ? shot(number, 150) : shot(number, 160),
      )
    open('/compare')
    expect(await screen.findByText('In range both times')).toBeInTheDocument()
    expect(loaded.mock.calls).toEqual([
      ['old', 2],
      ['recent', 7],
    ])
    expect(screen.getByRole('combobox', { name: 'Then: video' })).toHaveValue('old')
    expect(screen.getByRole('combobox', { name: 'Now: shot' })).toHaveValue('7')
  })
})

describe('progress', () => {
  it('leads with the measurements that have a good range', async () => {
    const point = {
      session_id: 's1',
      recorded_on: '2026-12-01',
      average: 150,
      shots: 1,
      in_range: 1,
      low: 140,
      high: 170,
    }
    vi.spyOn(api, 'sessions').mockResolvedValue([])
    vi.spyOn(api, 'history').mockResolvedValue({
      is_sample: false,
      shot_types: [{ type: 'bandeja', sessions: 1, shots: 1 }],
      shot_type: 'bandeja',
      sessions: [{ id: 's1', title: 'Mine', recorded_on: '2026-12-01', shots: 1 }],
      measures: [
        { key: 'ball_height', points: [{ ...point, low: null, high: null, in_range: null }] },
        { key: 'elbow_angle', points: [point] },
      ],
    })
    open('/history')
    const more = (await screen.findByText('1 more, without a good range')).closest('details')!
    expect(more).not.toHaveAttribute('open')
    expect(within(more).getByText('Ball height')).toBeInTheDocument()
    expect(within(more).queryByText('Elbow angle')).not.toBeInTheDocument()
  })
})
