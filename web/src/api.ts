import { createApi } from './core/api'
import { demoFetch } from './demo/fetch'

/** The preview build has no backend: it answers from recorded sample responses. */
export const IS_PREVIEW = import.meta.env.MODE === 'preview'

export const api = createApi('', IS_PREVIEW ? demoFetch : undefined)
