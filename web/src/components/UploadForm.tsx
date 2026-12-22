import { useState } from 'react'
import type { SessionDetail } from '../core/types'
import { ErrorNote } from './Notes'
import { useUpload } from './useUpload'
import { UploadProgress, VideoPicker } from './VideoPicker'

/** Adds the video to a session whose first upload didn't finish. */
export function UploadForm({ session }: { session: SessionDetail }) {
  const [file, setFile] = useState<File | null>(null)
  const upload = useUpload()
  const busy = upload.progress !== null
  return (
    <div className="upload-again">
      <VideoPicker file={file} onChange={setFile} disabled={busy} />
      {upload.error && <ErrorNote error={upload.error} />}
      <UploadProgress upload={upload} />
      {!busy && (
        <button
          type="button"
          className="button"
          disabled={!file}
          onClick={() => upload.start(file!, async () => session.id)}
        >
          Upload
        </button>
      )}
    </div>
  )
}
