import { useState, type FormEvent, type ReactNode } from 'react'
import { api } from '../api'
import { Choice } from '../components/Choice'
import { FilmingTips } from '../components/FilmingTips'
import { Icon } from '../components/Icon'
import { ErrorNote } from '../components/Notes'
import { PageHead } from '../components/PageHead'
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
const HEIGHT_KEY = 'padel-height'

// Storage can be switched off in the browser. Then the player just fills these in again.
function remembered(key: string): string {
  try {
    return localStorage.getItem(key) ?? ''
  } catch {
    return ''
  }
}

function remember(key: string, value: string) {
  try {
    localStorage.setItem(key, value)
  } catch {
    // Nothing to do, see above
  }
}

function rememberedHand(): Handedness | null {
  const hand = remembered(HAND_KEY)
  return hand === 'left' || hand === 'right' ? hand : null
}

export function NewSessionPage() {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [day, setDay] = useState(() => toDay(new Date()))
  const [kind, setKind] = useState<SessionKind>('training')
  const [camera, setCamera] = useState<CameraAngle>('back')
  const [position, setPosition] = useState<PlayerPosition | null>(null)
  const [hand, setHand] = useState(rememberedHand)
  const [height, setHeight] = useState(() => remembered(HEIGHT_KEY))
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
    remember(HAND_KEY, hand!)
    remember(HEIGHT_KEY, height)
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
          height_cm: height ? Number(height) : null,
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
    <form className="page" onSubmit={submit}>
      <PageHead title="Add a video">
        A training clip or a full match. Use the original file, not one sent over WhatsApp.
      </PageHead>
      <div className="new-session">
        <fieldset className="steps" disabled={busy}>
          <legend className="hidden">About this video</legend>
          <Step number={1} title="Your video" done={file !== null}>
            <VideoPicker file={file} onChange={chooseFile} disabled={busy} />
            <Choice
              legend="What is it?"
              value={kind}
              onChange={setKind}
              options={[
                {
                  value: 'training',
                  title: 'Training clip',
                  text: 'Drills, with the ball tracked',
                },
                { value: 'match', title: 'Full match', text: 'Points, with every shot found' },
              ]}
            />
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
          </Step>
          <Step number={2} title="You on the court" done={position !== null && hand !== null}>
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
            <label className="field height">
              Your height in cm (optional)
              <input
                type="number"
                inputMode="numeric"
                min={100}
                max={230}
                value={height}
                onChange={(event) => setHeight(event.target.value)}
              />
              <small>Makes distances and good ranges fit your body.</small>
            </label>
          </Step>
          <Step number={3} title="What to analyse" done={focus !== 'shots' || types.length > 0}>
            <Choice
              legend="What should be analysed?"
              hideLegend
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
          </Step>
        </fieldset>
        <FilmingTips />
        <footer className="card submit">
          {upload.error && <ErrorNote error={upload.error} />}
          <UploadProgress upload={upload} />
          {!busy && (
            <>
              <p>
                {missing.length > 0
                  ? `Still needed: ${missing.join(', ')}`
                  : 'Everything is ready to upload.'}
              </p>
              <button type="submit" className="button" disabled={missing.length > 0}>
                Upload video
              </button>
            </>
          )}
        </footer>
      </div>
    </form>
  )
}

interface StepProps {
  number: number
  title: string
  done: boolean
  children: ReactNode
}

function Step({ number, title, done, children }: StepProps) {
  return (
    <section className="card step">
      <h2>
        <span className={done ? 'number done' : 'number'}>
          {done ? <Icon name="check" /> : number}
        </span>
        {title}
        {done && <span className="hidden">, done</span>}
      </h2>
      {children}
    </section>
  )
}
