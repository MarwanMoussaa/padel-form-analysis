import { useMemo, useState } from 'react'
import { api } from '../api'
import { FULL_FRAME, playerCrop, trackRange } from '../core/pose'
import { SHOT_NAMES } from '../core/shots'
import type { SessionDetail, Shot } from '../core/types'
import { useShot } from '../queries'
import { ErrorNote } from './Notes'
import { PlaybackControls } from './PlaybackControls'
import { Segmented } from './Segmented'
import { Stage } from './Stage'
import { usePlayback } from './usePlayback'

const VIEWS: { value: View; label: string }[] = [
  { value: 'close', label: 'Close-up' },
  { value: 'court', label: 'Whole court' },
]

type View = 'close' | 'court'

const STAGE_ASPECT = 4 / 3

/** One shot with its controls. The chosen view stays when another shot is picked. */
export function ShotPlayer({ session, number }: { session: SessionDetail; number: number }) {
  const [view, setView] = useState<View>('close')
  const { data: shot, error, refetch } = useShot(session.id, number)

  return (
    <div className="shot-player">
      {shot ? (
        // A new shot starts again at its own contact
        <Player key={number} session={session} shot={shot} view={view} />
      ) : (
        <div className="stage" style={{ aspectRatio: STAGE_ASPECT }}>
          {error && <ErrorNote error={error} retry={refetch} />}
        </div>
      )}
      <Segmented label="View" options={VIEWS} value={view} onChange={setView} />
    </div>
  )
}

function Player({ session, shot, view }: { session: SessionDetail; shot: Shot; view: View }) {
  const playback = usePlayback(trackRange(shot.track))
  const frameAspect = session.frame_aspect ?? 16 / 9
  const crop = useMemo(() => playerCrop(shot.track, frameAspect, STAGE_ASPECT), [shot, frameAspect])
  return (
    <>
      <Stage
        figures={[{ track: shot.track }]}
        hand={session.handedness}
        playback={playback}
        frameAspect={frameAspect}
        aspect={view === 'close' ? STAGE_ASPECT : frameAspect}
        crop={view === 'close' ? crop : FULL_FRAME}
        court={session.court}
        video={
          session.video
            ? { url: api.videoUrl(session.id), contactTime: shot.contact_time_s }
            : undefined
        }
        label={`Body and ball position, ${SHOT_NAMES[shot.type].toLowerCase()}, shot ${shot.number}`}
      />
      <PlaybackControls playback={playback} />
    </>
  )
}
