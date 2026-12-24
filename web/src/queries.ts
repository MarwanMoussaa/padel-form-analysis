import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api, loadVideo } from './api'
import type { SessionDetail, ShotType } from './core/types'

const isWaiting = (session?: SessionDetail) =>
  session?.status === 'queued' || session?.status === 'processing'

export const useSessions = () => useQuery({ queryKey: ['sessions'], queryFn: api.sessions })

export const useSession = (id: string | undefined) =>
  useQuery({
    queryKey: ['sessions', id],
    queryFn: () => api.session(id!),
    enabled: id !== undefined,
    // Look for the result while the video is being analysed
    refetchInterval: (query) => (isWaiting(query.state.data) ? 10_000 : false),
  })

export const useShot = (id: string | undefined, number: number | undefined) =>
  useQuery({
    queryKey: ['sessions', id, 'shots', number],
    queryFn: () => api.shot(id!, number!),
    enabled: id !== undefined && number !== undefined,
    staleTime: Infinity,
  })

export const useHistory = (shotType?: ShotType) =>
  useQuery({
    queryKey: ['history', shotType],
    queryFn: () => api.history(shotType),
    placeholderData: keepPreviousData,
  })

/** Where a session's video can be played from, once that is known. */
export const useVideoUrl = (session: SessionDetail) =>
  useQuery({
    queryKey: ['video', session.id],
    queryFn: () => loadVideo(session.id),
    enabled: session.video !== null,
    staleTime: Infinity,
    gcTime: Infinity,
  }).data
