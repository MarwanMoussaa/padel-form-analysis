import type { History, SessionCreate, SessionDetail, SessionSummary, Shot, ShotType } from './types'

/** A failed request, with a message that can be shown to the player. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const UNREACHABLE = "The app can't reach its analysis server. Start the backend, then try again."

function errorMessage(status: number, body: string): string {
  try {
    const { detail } = JSON.parse(body)
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) return detail.map((item) => item.msg).join('. ')
  } catch {
    // Not JSON. The dev proxy answers like this when the backend is not running.
    if (status >= 500) return UNREACHABLE
  }
  return `The server answered with an error (${status}).`
}

type Fetch = (path: string, init?: RequestInit) => Promise<Response>

export function createApi(baseUrl: string, fetcher: Fetch = (path, init) => fetch(path, init)) {
  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    let response: Response
    try {
      response = await fetcher(baseUrl + path, init)
    } catch {
      throw new ApiError(0, UNREACHABLE)
    }
    const body = await response.text()
    if (!response.ok) throw new ApiError(response.status, errorMessage(response.status, body))
    return (body ? JSON.parse(body) : undefined) as T
  }

  return {
    sessions: () => request<SessionSummary[]>('/api/sessions'),
    session: (id: string) => request<SessionDetail>(`/api/sessions/${id}`),
    shot: (id: string, number: number) => request<Shot>(`/api/sessions/${id}/shots/${number}`),
    history: (shotType?: ShotType) =>
      request<History>(`/api/history${shotType ? `?shot_type=${shotType}` : ''}`),
    createSession: (session: SessionCreate) =>
      request<SessionDetail>('/api/sessions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(session),
      }),
    deleteSession: (id: string) => request<void>(`/api/sessions/${id}`, { method: 'DELETE' }),
    loadSamples: () => request<void>('/api/samples', { method: 'POST' }),
    clearSamples: () => request<void>('/api/samples', { method: 'DELETE' }),
    videoUrl: (id: string) => `${baseUrl}/api/sessions/${id}/video`,

    /** Uses XMLHttpRequest because fetch cannot report upload progress. */
    uploadVideo: (
      id: string,
      video: Blob,
      name: string,
      onProgress: (fraction: number) => void,
      signal?: AbortSignal,
    ) =>
      new Promise<SessionDetail>((resolve, reject) => {
        const xhr = new XMLHttpRequest()
        xhr.open('PUT', `${baseUrl}/api/sessions/${id}/video?name=${encodeURIComponent(name)}`)
        xhr.upload.onprogress = (event) => onProgress(event.loaded / event.total)
        xhr.onload = () =>
          xhr.status < 300
            ? resolve(JSON.parse(xhr.responseText))
            : reject(new ApiError(xhr.status, errorMessage(xhr.status, xhr.responseText)))
        xhr.onerror = () => reject(new ApiError(0, 'The upload was interrupted. Try again.'))
        xhr.onabort = () => reject(new ApiError(0, 'Upload cancelled.'))
        signal?.addEventListener('abort', () => xhr.abort())
        xhr.send(video)
      }),
  }
}

export type Api = ReturnType<typeof createApi>
