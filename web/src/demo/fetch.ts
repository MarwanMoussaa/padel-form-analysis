/**
 * Answers API reads from responses recorded by `python -m app.record_preview`, for the preview
 * build, which runs without a backend.
 */
type Responses = Record<string, unknown>

// A glob, because the file is generated and only the preview build needs it
const files = import.meta.glob<{ default: Responses }>('./responses.json')

export async function demoFetch(path: string, init?: RequestInit): Promise<Response> {
  if (init?.method && init.method !== 'GET') {
    return Response.json(
      { detail: 'This preview only shows sample data. Run the app on your computer to do this.' },
      { status: 503 },
    )
  }
  const body = (await files['./responses.json']()).default[path]
  return body === undefined
    ? Response.json({ detail: 'This is not part of the preview.' }, { status: 404 })
    : Response.json(body)
}

/**
 * Samples with real players have their video beside the preview's page. It is downloaded whole,
 * because jumping around in a video needs range requests, which the page's host may not answer.
 */
export async function demoVideo(id: string): Promise<string> {
  const response = await fetch(`videos/${id}.mp4`)
  if (!response.ok) throw new Error(`The video could not be loaded (${response.status}).`)
  return URL.createObjectURL(new Blob([await response.arrayBuffer()], { type: 'video/mp4' }))
}
