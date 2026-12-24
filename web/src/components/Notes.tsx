import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { api, IS_PREVIEW } from '../api'
import { useSessions } from '../queries'
import { Icon } from './Icon'

/** Grey blocks in the shape of a page, so nothing jumps when the real one arrives. */
export function Loading() {
  return (
    <div className="page loading" role="status">
      <span className="hidden">Loading…</span>
      <i className="bone title" />
      <i className="bone large" />
      <i className="bone" />
    </div>
  )
}

export function ErrorNote({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div className="note problem" role="alert">
      <p>{error.message}</p>
      {retry && (
        <button type="button" className="quiet" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  )
}

/** The whole page failed to load. */
export function ErrorPage(props: { error: Error; retry?: () => void }) {
  return (
    <div className="page">
      <ErrorNote {...props} />
    </div>
  )
}

/** Says that these are samples on one line, and where they come from once opened. */
export function SampleNote() {
  const client = useQueryClient()
  const { data: sessions } = useSessions()
  const filmed = sessions?.some((session) => session.is_sample && session.video)
  const clear = useMutation({
    mutationFn: api.clearSamples,
    onSuccess: () => client.invalidateQueries(),
  })
  return (
    <details className="sample-note">
      <summary>
        Sample data, not your own shots
        <Icon name="down" />
      </summary>
      <p>
        {filmed ? (
          <>
            Real shots from a 2022 professional final, tracked by{' '}
            <a href="https://doi.org/10.5281/zenodo.14653706" target="_blank" rel="noreferrer">
              PadelTracker100
            </a>
            . The dates are made up, and the tips are only examples.
          </>
        ) : (
          'Made up to show how the app works, not coaching advice.'
        )}
      </p>
      {!IS_PREVIEW && (
        <button
          type="button"
          className="quiet"
          onClick={() => clear.mutate()}
          disabled={clear.isPending}
        >
          Remove samples
        </button>
      )}
      {clear.error && <p role="alert">{clear.error.message}</p>}
    </details>
  )
}

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="page">
      <section className="card empty">
        <h1>{title}</h1>
        {children}
      </section>
    </div>
  )
}
