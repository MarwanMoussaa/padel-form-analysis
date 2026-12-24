import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import { routes } from '../App'
import type { SessionDetail } from '../core/types'
import { fix, session, shot } from '../testing/data'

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

describe('sessions', () => {
  it('welcomes a new player and can load samples', async () => {
    const list = vi.spyOn(api, 'sessions').mockResolvedValue([])
    const load = vi.spyOn(api, 'loadSamples').mockResolvedValue()
    const { user } = open('/')
    await user.click(await screen.findByRole('button', { name: /sample data/ }))
    expect(load).toHaveBeenCalledOnce()
    expect(list.mock.calls.length).toBeGreaterThan(1)
  })

  it('leads with a real report, even when a sample is newer', async () => {
    const real = session({ id: 'real', title: 'Mine', shots: [shot(1, 100)] })
    vi.spyOn(api, 'sessions').mockResolvedValue([
      session({ id: 'sample', is_sample: true, recorded_on: '2027-01-01' }),
      real,
    ])
    const detail = vi.spyOn(api, 'session').mockResolvedValue(real)
    vi.spyOn(api, 'shot').mockResolvedValue(shot(1, 100))
    open('/')
    await screen.findByText(/^Mine, /)
    expect(detail).toHaveBeenCalledWith('real')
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
    expect(within(unsure).getByRole('button')).toHaveTextContent('Maybe')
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
    expect(await screen.findByRole('heading', { name: 'Not sure' })).toBeInTheDocument()
    expect(screen.getByText('How: Turn more')).toBeInTheDocument()
    expect(screen.queryByText(/Nothing to fix/)).not.toBeInTheDocument()

    open('/')
    expect(await screen.findByRole('heading', { name: 'Turn more' })).toBeInTheDocument()
    expect(screen.getByText('Not sure yet, but seen in 2 of 2 bandejas.')).toBeInTheDocument()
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
    await user.click(await screen.findByRole('button', { name: 'Delete this session' }))
    expect(remove).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Delete session' }))
    expect(remove).toHaveBeenCalledWith('s1')
    await vi.waitFor(() => expect(router.state.location.pathname).toBe('/'))
  })
})

describe('adding a video', () => {
  const clip = new File(['video'], 'drill.mp4', {
    type: 'video/mp4',
    lastModified: new Date(2026, 10, 5, 23, 30).getTime(),
  })

  async function fill(user: ReturnType<typeof userEvent.setup>) {
    await user.upload(screen.getByLabelText(/Choose a video/), clip)
    await user.click(screen.getByRole('radio', { name: 'Near right' }))
    await user.click(screen.getByRole('radio', { name: 'Left' }))
  }

  it('asks for what is missing, then sends the details and the video', async () => {
    const create = vi.spyOn(api, 'createSession').mockResolvedValue(session({ id: 'new' }))
    const send = vi.spyOn(api, 'uploadVideo').mockResolvedValue(session({ id: 'new' }))
    serve(session({ id: 'new', status: 'queued' }))
    const { user, router } = open('/new')
    const submit = screen.getByRole('button', { name: 'Upload video' })
    expect(submit).toBeDisabled()
    await fill(user)
    await user.click(screen.getByRole('radio', { name: /Certain shots/ }))
    expect(submit).toBeDisabled()
    expect(screen.getByText('Still needed: at least one shot')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Víbora' }))
    await user.type(screen.getByLabelText(/Your height/), '178')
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
    const { user } = open('/compare')
    expect(await screen.findByText('In range both times')).toBeInTheDocument()
    expect(loaded.mock.calls).toEqual([
      ['old', 2],
      ['recent', 7],
    ])

    await user.click(screen.getByRole('button', { name: 'Swap then and now' }))
    expect(screen.getByRole('combobox', { name: 'Then: session' })).toHaveValue('recent')
    expect(screen.getByRole('combobox', { name: 'Now: shot' })).toHaveValue('2')
  })
})
