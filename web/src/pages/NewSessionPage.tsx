import { useState, type FormEvent } from 'react'
import { api } from '../api'
import { Choice } from '../components/Choice'
import { ErrorNote } from '../components/Notes'
import { PositionPicker } from '../components/PositionPicker'
import { useUpload } from '../components/useUpload'
import { UploadProgress, VideoPicker } from '../components/VideoPicker'
import { formatDay, toDay } from '../core/format'
import { SHOT_GROUPS, SHOT_NAMES } from '../core/shots'
import type {
  CameraAngle,
  Focus,
  Handedness,
  PlayerPosition,
  SessionKind,
  ShotType,
} from '../core/types'

const HAND_KEY = 'padel-hand'

// Storage can be switched off in the browser. Then the player just picks the hand again.
function rememberedHand(): Handedness | null {
  try {
    const hand = localStorage.getItem(HAND_KEY)
    return hand === 'left' || hand === 'right' ? hand : null
  } catch {
    return null
  }
}

function rememberHand(hand: Handedness) {
  try {
    localStorage.setItem(HAND_KEY, hand)
  } catch {
    // Nothing to do, see above
  }
}

export function NewSessionPage() {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [day, setDay] = useState(() => toDay(new Date()))
  const [kind, setKind] = useState<SessionKind>('training')
  const [camera, setCamera] = useState<CameraAngle>('back')
  const [position, setPosition] = useState<PlayerPosition | null>(null)
  const [hand, setHand] = useState(rememberedHand)
  const [focus, setFocus] = useState<Focus>('everything')
  const [types, setTypes] = useState<ShotType[]>([])
  const upload = useUpload()
  const busy = upload.progress !== null
  const defaultTitle = `${kind === 'match' ? 'Match' : 'Training'}, ${day ? formatDay(day) : ''}`

  function chooseFile(next: File) {
    setFile(next)
    // Phones keep the recording date on the file
    setDay(toDay(new Date(next.lastModified)))
  }

  function toggleType(type: ShotType) {
    setTypes((current) =>
      current.includes(type) ? current.filter((other) => other !== type) : [...current, type],
    )
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    rememberHand(hand!)
    void upload.start(
      file!,
      async () => {
        const session = await api.createSession({
          title: title.trim() || defaultTitle,
          recorded_on: day,
          kind,
          camera_angle: camera,
          player_position: position!,
          handedness: hand!,
          focus,
          shot_types: focus === 'shots' ? types : [],
        })
        return session.id
      },
      api.deleteSession,
    )
  }

  const missing = [
    !file && 'a video',
    !position && 'where you are on court',
    !hand && 'your hitting hand',
    focus === 'shots' && types.length === 0 && 'at least one shot',
  ].filter((item) => item !== false)

  return (
    <form className="page new-session" onSubmit={submit}>
      <header className="title">
        <h1>Add a video</h1>
        <p>A training clip or a full match. Use the original file, not one sent over WhatsApp.</p>
      </header>
      <div className="split">
        <div className="sticky">
          <VideoPicker file={file} onChange={chooseFile} disabled={busy} />
          <section className="tips">
            <h2>For the best result</h2>
            <ul>
              <li>Film from behind the back glass, in the middle and as high as you can.</li>
              <li>Keep your whole half of the court in the picture.</li>
              <li>Use 1080p at 60 frames a second, in good light.</li>
              <li>Keep the phone still, on a tripod or fixed to the fence.</li>
              <li>Ask the other players before you film them.</li>
            </ul>
          </section>
        </div>
        <fieldset className="fields" disabled={busy}>
          <legend className="hidden">About this video</legend>
          <Choice
            legend="What is it?"
            value={kind}
            onChange={setKind}
            options={[
              { value: 'training', title: 'Training clip', text: 'Drills, with the ball tracked' },
              { value: 'match', title: 'Full match', text: 'Points, with every shot found' },
            ]}
          />
          <div className="pair">
            <label className="field">
              Name
              <input
                type="text"
                value={title}
                maxLength={120}
                placeholder={defaultTitle}
                onChange={(event) => setTitle(event.target.value)}
              />
            </label>
            <label className="field">
              Filmed on
              <input
                type="date"
                value={day}
                required
                onChange={(event) => setDay(event.target.value)}
              />
            </label>
          </div>
          <Choice
            legend="Where was the camera?"
            value={camera}
            onChange={setCamera}
            options={[
              { value: 'back', title: 'Behind the court', text: 'Best supported' },
              { value: 'front', title: 'In front', text: 'Comes later' },
              { value: 'side', title: 'At the side', text: 'Comes later' },
            ]}
          />
          <PositionPicker value={position} onChange={setPosition} />
          <Choice
            legend="Which hand do you hit with?"
            value={hand}
            onChange={setHand}
            options={[
              { value: 'right', title: 'Right' },
              { value: 'left', title: 'Left' },
            ]}
          />
          <Choice
            legend="What should be analysed?"
            value={focus}
            onChange={setFocus}
            options={[
              { value: 'everything', title: 'Everything', text: 'All shots and movement' },
              { value: 'shots', title: 'Certain shots', text: 'You choose which' },
              { value: 'movement', title: 'Movement', text: 'Position and distance only' },
            ]}
          />
          {focus === 'shots' && (
            <div className="shot-groups">
              {SHOT_GROUPS.map((group) => (
                <div key={group.name} role="group" aria-label={group.name}>
                  <h3>{group.name}</h3>
                  <div className="chips">
                    {group.types.map((type) => (
                      <button
                        key={type}
                        type="button"
                        aria-pressed={types.includes(type)}
                        onClick={() => toggleType(type)}
                      >
                        {SHOT_NAMES[type]}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </fieldset>
      </div>
      <footer className="submit">
        {upload.error && <ErrorNote error={upload.error} />}
        <UploadProgress upload={upload} />
        {!busy && (
          <>
            <button type="submit" className="button" disabled={missing.length > 0}>
              Upload video
            </button>
            {missing.length > 0 && <span>Still needed: {missing.join(', ')}</span>}
          </>
        )}
      </footer>
    </form>
  )
}
