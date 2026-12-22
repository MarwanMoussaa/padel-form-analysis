import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { api, IS_PREVIEW } from '../api'

export function Loading() {
  return (
    <p className="loading" role="status">
      Loading…
    </p>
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

/** Says clearly that the numbers are not from a real video. */
export function SampleNote({ children }: { children?: ReactNode }) {
  const client = useQueryClient()
  const clear = useMutation({
    mutationFn: api.clearSamples,
    onSuccess: () => client.invalidateQueries(),
  })
  return (
    <div className="note sample">
      <p>
        <strong>Sample data.</strong> These shots, ranges and tips are made up to show how the app
        works. They are not coaching advice. {children}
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
    </div>
  )
}

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="empty">
      <h1>{title}</h1>
      {children}
    </section>
  )
}
