import { useCallback, useState, type DragEvent } from 'react'
import { formatBytes } from '../core/format'
import { Icon } from './Icon'
import type { Upload } from './useUpload'

const TYPES = '.mp4,.mov,.m4v,.mkv,.webm'

interface Props {
  file: File | null
  onChange: (file: File) => void
  disabled: boolean
}

export function VideoPicker({ file, onChange, disabled }: Props) {
  const [over, setOver] = useState(false)

  function choose(next: File | undefined) {
    if (next && !disabled) onChange(next)
  }

  function drop(event: DragEvent) {
    event.preventDefault()
    setOver(false)
    choose(event.dataTransfer.files[0])
  }

  return (
    <div
      className={`picker-drop ${over ? 'over' : ''} ${file ? 'chosen' : ''}`}
      onDragOver={(event) => {
        event.preventDefault()
        setOver(true)
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
    >
      {file && <Preview key={`${file.name} ${file.size} ${file.lastModified}`} file={file} />}
      <label className="file">
        <input
          type="file"
          accept={TYPES}
          disabled={disabled}
          onChange={(event) => choose(event.target.files?.[0])}
        />
        {!file && <Icon name="film" />}
        <strong>{file ? file.name : 'Choose a video'}</strong>
        <span>
          {file
            ? `${formatBytes(file.size)}. Choose a different one`
            : 'or drop it here. MP4, MOV, MKV or WebM'}
        </span>
      </label>
    </div>
  )
}

function Preview({ file }: { file: File }) {
  const [playable, setPlayable] = useState(true)
  const load = useCallback(
    (video: HTMLVideoElement) => {
      video.src = URL.createObjectURL(file)
      return () => URL.revokeObjectURL(video.src)
    },
    [file],
  )
  return playable ? (
    <video ref={load} controls muted playsInline onError={() => setPlayable(false)} />
  ) : (
    <p>This browser can't play this video here, but it can still be uploaded.</p>
  )
}

export function UploadProgress({ upload }: { upload: Upload }) {
  if (upload.progress === null) return null
  const percent = Math.floor(upload.progress * 100)
  return (
    <div className="upload-progress">
      <progress value={upload.progress} aria-label="Upload" />
      <span>{percent < 100 ? `${percent}% uploaded` : 'Checking the video…'}</span>
      <button type="button" className="quiet" onClick={upload.cancel}>
        Cancel
      </button>
    </div>
  )
}
