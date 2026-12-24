import { createApi } from './core/api'
import { demoFetch, demoVideo } from './demo/fetch'

/** The preview build has no backend: it answers from recorded sample responses. */
export const IS_PREVIEW = import.meta.env.MODE === 'preview'

export const api = createApi('', IS_PREVIEW ? demoFetch : undefined)

/** The address of a session's video. */
export const loadVideo = async (id: string): Promise<string> =>
  IS_PREVIEW ? demoVideo(id) : api.videoUrl(id)
