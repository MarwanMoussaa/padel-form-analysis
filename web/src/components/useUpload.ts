import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { useBlocker, useNavigate } from 'react-router'
import { api } from '../api'

/** Sends a video and then opens its session. Guards against leaving halfway. */
export function useUpload() {
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const abort = useRef<AbortController | null>(null)
  const navigate = useNavigate()
  const client = useQueryClient()
  const busy = progress !== null

  useBlocker(
    () => abort.current !== null && !window.confirm('The upload will stop. Leave this page?'),
  )
  useEffect(() => {
    if (!busy) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [busy])
  useEffect(() => () => abort.current?.abort(), [])

  /** `prepare` returns the session id. If the upload fails, `undo` gets that id. */
  async function start(
    file: File,
    prepare: () => Promise<string>,
    undo?: (id: string) => Promise<unknown>,
  ) {
    const controller = new AbortController()
    abort.current = controller
    setError(null)
    setProgress(0)
    let id: string | undefined
    try {
      id = await prepare()
      controller.signal.throwIfAborted()
      await api.uploadVideo(id, file, file.name, setProgress, controller.signal)
      abort.current = null
      await client.invalidateQueries()
      await navigate(`/sessions/${id}`)
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason as Error)
      if (id && undo) await undo(id).catch(() => {})
    } finally {
      abort.current = null
      setProgress(null)
    }
  }

  return { progress, error, start, cancel: () => abort.current?.abort() }
}

export type Upload = ReturnType<typeof useUpload>
