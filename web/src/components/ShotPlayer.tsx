import { useMemo, useState } from 'react'
import { api } from '../api'
import { FULL_FRAME, playerCrop, trackRange } from '../core/pose'
import { SHOT_NAMES } from '../core/shots'
import type { SessionDetail, Shot } from '../core/types'
import { useShot } from '../queries'
import { Icon } from './Icon'
import { ErrorNote } from './Notes'
import { describeMoment, PlaybackControls } from './PlaybackControls'
import { Stage } from './Stage'
import { usePlayback } from './usePlayback'

const STAGE_ASPECT = 4 / 3

/** One shot with its controls. The chosen view stays when another shot is picked. */
export function ShotPlayer({ session, number }: { session: SessionDetail; number: number }) {
  const [close, setClose] = useState(true)
  const { data: shot, error, refetch } = useShot(session.id, number)

  return (
    <div className="player">
      {shot ? (
        // A new shot starts again at its own contact
        <Player
          key={number}
          session={session}
          shot={shot}
          close={close}
          onZoom={() => setClose(!close)}
        />
      ) : (
        <>
          <div className="stage" style={{ aspectRatio: STAGE_ASPECT }}>
            {error && <ErrorNote error={error} retry={refetch} />}
          </div>
          <div className="controls" />
        </>
      )}
    </div>
  )
}

interface PlayerProps {
  session: SessionDetail
  shot: Shot
  close: boolean
  onZoom: () => void
}

function Player({ session, shot, close, onZoom }: PlayerProps) {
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
        aspect={close ? STAGE_ASPECT : frameAspect}
        crop={close ? crop : FULL_FRAME}
        court={session.court}
        video={
          session.video
            ? { url: api.videoUrl(session.id), contactTime: shot.contact_time_s }
            : undefined
        }
        label={`Body and ball position, ${SHOT_NAMES[shot.type].toLowerCase()}, shot ${shot.number}`}
      >
        <output className="over-stage moment">{describeMoment(playback.t)}</output>
        <button type="button" className="over-stage zoom" onClick={onZoom}>
          <Icon name={close ? 'zoomOut' : 'zoomIn'} />
          {close ? 'Whole court' : 'Close-up'}
        </button>
      </Stage>
      <PlaybackControls playback={playback} />
    </>
  )
}
