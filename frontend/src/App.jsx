import { useState, useEffect, useCallback } from 'react'
import FileUpload from './components/FileUpload'
import ChatWindow from './components/ChatWindow'
import Lightbox from './components/Lightbox'
import { mediaUrl } from './media'
import './App.css'

const API = import.meta.env.VITE_API_URL || ''

// An image tile; falls back to the file name if the file can't be loaded
// (e.g. it was indexed earlier and is not stored on this server).
function ImageTile({ doc, onOpen }) {
  const [failed, setFailed] = useState(false)
  if (failed) return <div className="image-tile-missing" title={doc.name}>{doc.name}</div>
  return (
    <button type="button" className="image-tile" onClick={onOpen} title={doc.name} aria-label={`View ${doc.name}`}>
      <img
        src={mediaUrl(doc.image_url)}
        alt={doc.name}
        loading="lazy"
        onError={() => setFailed(true)}
      />
      <span className="image-tile-label">{doc.name.replace(/\.[^.]+$/, '')}</span>
    </button>
  )
}

function FileRow({ icon, name }) {
  return (
    <li className="file-item" title={name}>
      <span className="file-icon">{icon}</span>
      <span className="file-name">{name}</span>
    </li>
  )
}

export default function App() {
  const [docs, setDocs] = useState([])
  const [online, setOnline] = useState(null) // null = checking, true/false afterwards
  const [viewer, setViewer] = useState(null) // index of the library image open in the viewer

  // Everything already in the database, not just what was uploaded in this session.
  const loadDocs = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/documents`)
      if (!res.ok) throw new Error('bad status')
      const data = await res.json()
      if (!Array.isArray(data.documents)) throw new Error('bad reply')
      setDocs(data.documents)
      setOnline(true)
    } catch {
      setOnline(false) // keep whatever list we already have
    }
  }, [])

  useEffect(() => { loadDocs() }, [loadDocs])

  const texts  = docs.filter((d) => d.type === 'text')
  const images = docs.filter((d) => d.type === 'image')
  const songs  = docs.filter((d) => d.type === 'audio')

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M4 5a2 2 0 0 1 2-2h9l5 5v11a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z" />
              <path d="M14 3v6h6" />
              <path d="M8 14h8M8 18h5" />
            </svg>
          </div>
          <div>
            <h1>RAG Demo</h1>
            <p>Ask questions about your documents, images and songs</p>
          </div>
        </div>
        <span className={`status-pill ${online === null ? '' : online ? 'online' : 'offline'}`}>
          <span className="status-dot" />
          {online === null ? 'Connecting…' : online ? 'Connected' : 'Server unreachable'}
        </span>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <FileUpload onUpload={loadDocs} />

          <section className="library">
            <div className="library-head">
              <h3>Library</h3>
              <span className="count">{docs.length}</span>
            </div>

            {docs.length === 0 && (
              <div className="library-empty">
                {online === false ? 'Cannot reach the server.' : 'Nothing indexed yet. Upload a file to get started.'}
              </div>
            )}

            {texts.length > 0 && (
              <div className="library-group">
                <span className="group-label">Documents ({texts.length})</span>
                <ul className="file-list">
                  {texts.map((d) => <FileRow key={`t:${d.name}`} icon="📄" name={d.name} />)}
                </ul>
              </div>
            )}

            {images.length > 0 && (
              <div className="library-group">
                <span className="group-label">Images ({images.length})</span>
                <div className="image-grid">
                  {images.map((d, i) => <ImageTile key={`i:${d.name}`} doc={d} onOpen={() => setViewer(i)} />)}
                </div>
              </div>
            )}

            {songs.length > 0 && (
              <div className="library-group">
                <span className="group-label">Songs ({songs.length})</span>
                <ul className="file-list">
                  {songs.map((d) => <FileRow key={`a:${d.name}`} icon="🎵" name={d.name} />)}
                </ul>
              </div>
            )}
          </section>
        </aside>

        <main className="chat-area">
          <ChatWindow stats={{ documents: texts.length, images: images.length, songs: songs.length }} />
        </main>
      </div>

      {viewer !== null && (
        <Lightbox
          items={images.map((d) => ({ src: mediaUrl(d.image_url), name: d.name }))}
          index={viewer}
          onClose={() => setViewer(null)}
          onNav={setViewer}
        />
      )}
    </div>
  )
}
