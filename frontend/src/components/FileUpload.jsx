import { useState, useRef } from 'react'
import './FileUpload.css'

const API = import.meta.env.VITE_API_URL || ''

export default function FileUpload({ onUpload }) {
  const [dragging, setDragging] = useState(false)
  const [status, setStatus]     = useState(null)  // { type: 'ok'|'err', msg }
  const [loading, setLoading]   = useState(false)
  const inputRef = useRef()

  async function uploadOne(file) {
    const form = new FormData()
    form.append('file', file)
    const res  = await fetch(`${API}/api/upload`, { method: 'POST', body: form })
    const text = await res.text()
    let data
    try { data = JSON.parse(text) } catch { data = { detail: text } }
    if (!res.ok) throw new Error(data.detail || 'Upload failed')
    if (data.chunks === undefined) throw new Error('Unexpected reply from the server. Check the API address.')
    return data
  }

  // Accepts one or many files; uploads them one after another and reports the result.
  async function upload(fileList) {
    const files = Array.from(fileList || [])
    if (!files.length || loading) return
    setLoading(true)
    setStatus(null)
    let done = 0
    const failed = []
    for (const [i, file] of files.entries()) {
      setStatus({ type: 'ok', msg: `Uploading ${i + 1} of ${files.length}: ${file.name}…` })
      try {
        await uploadOne(file)
        done++
        onUpload()
      } catch (e) {
        failed.push(`${file.name} (${e.message})`)
      }
    }
    setLoading(false)
    if (inputRef.current) inputRef.current.value = ''
    if (failed.length) {
      setStatus({ type: 'err', msg: `Uploaded ${done} of ${files.length}. Failed: ${failed.join('; ')}` })
    } else {
      setStatus({ type: 'ok', msg: `Uploaded ${done} file${done === 1 ? '' : 's'} successfully.` })
    }
  }

  function onDrop(e) {
    e.preventDefault()
    setDragging(false)
    upload(e.dataTransfer.files)
  }

  return (
    <section className="upload-section">
      <h2>Add to library</h2>

      <div
        className={`drop-zone${dragging ? ' dragging' : ''}${loading ? ' busy' : ''}`}
        role="button"
        tabIndex={0}
        onClick={() => !loading && inputRef.current.click()}
        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && !loading && inputRef.current.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <div className="drop-icon">
          {loading ? (
            <span className="spinner" />
          ) : (
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <path d="M17 8l-5-5-5 5" />
              <path d="M12 3v12" />
            </svg>
          )}
        </div>
        <p className="drop-title">{loading ? 'Uploading…' : <>Drop files here or <b>browse</b></>}</p>
        <p className="hint">PDF, TXT, images (PNG, JPG, WEBP) or songs (MP3, WAV). Select as many as you like.</p>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.txt,.png,.jpg,.jpeg,.webp,.mp3,.wav,.ogg,.flac,.m4a,.aac"
          hidden
          onChange={(e) => upload(e.target.files)}
        />
      </div>

      {status && <p className={`status ${status.type}`}>{status.msg}</p>}
    </section>
  )
}
