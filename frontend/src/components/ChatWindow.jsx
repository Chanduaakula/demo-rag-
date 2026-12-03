import { useState, useRef, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import './ChatWindow.css'

const API = import.meta.env.VITE_API_URL || ''
const SOURCE_MIN_SCORE = 0.8   // document sources below this are weak matches: do not show them

const SUGGESTIONS = [
  { icon: '📄', text: 'Summarize the key points of my documents' },
  { icon: '🔎', text: 'What topics do my files cover?' },
  { icon: '🖼️', text: 'Show me images of a cat' },
  { icon: '🎵', text: 'Play a song' },
]

function MediaImage({ im }) {
  const [failed, setFailed] = useState(false)
  if (failed) return <div className="media-card missing">{im.source}</div>
  return (
    <figure className="media-card">
      <img src={`${API}${im.image_url}`} alt={im.source} loading="lazy" onError={() => setFailed(true)} />
      <figcaption title={im.source}>{im.source}</figcaption>
    </figure>
  )
}

function Markdown({ children }) {
  return (
    <div className="md">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{ a: (props) => <a {...props} target="_blank" rel="noreferrer" /> }}
      >
        {children}
      </ReactMarkdown>
    </div>
  )
}

function Message({ m }) {
  if (m.role === 'user') {
    return (
      <div className="msg user">
        <div className="avatar">You</div>
        <div className="bubble">
          {m.attachedUrl && <img className="attached-img" src={m.attachedUrl} alt="attached" />}
          {m.text}
        </div>
      </div>
    )
  }
  return (
    <div className={`msg assistant${m.error ? ' error' : ''}`}>
      <div className="avatar">AI</div>
      <div className="bubble">
        <Markdown>{m.text || ''}</Markdown>

        {m.images?.length > 0 && (
          <div className={`media-grid${m.images.length === 1 ? ' single' : ''}`}>
            {m.images.map((im, k) => <MediaImage key={k} im={im} />)}
          </div>
        )}

        {m.songs?.map((s, k) => (
          <div className="song" key={k}>
            <div className="song-name">🎵 <span>{s.source}</span></div>
            <audio controls preload="none" src={`${API}${s.audio_url}`} />
          </div>
        ))}

        {m.docs?.length > 0 && (
          <div className="sources">
            <span className="sources-label">Sources</span>
            {m.docs.map((d) => (
              <span className="source-chip" key={d} title={d}>📄 <span>{d}</span></span>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export default function ChatWindow() {
  const [messages, setMessages] = useState([])
  const [input,    setInput]    = useState('')
  const [loading,  setLoading]  = useState(false)
  const [attached, setAttached] = useState(null)  // { file, url } image to search by
  const bottomRef = useRef()
  const fileRef   = useRef()

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  function attach(file) {
    if (!file) return
    if (attached) URL.revokeObjectURL(attached.url)
    setAttached({ file, url: URL.createObjectURL(file) })
  }

  function clearAttached() {
    if (attached) URL.revokeObjectURL(attached.url)
    setAttached(null)
    if (fileRef.current) fileRef.current.value = ''
  }

  async function send(preset) {
    const q = (typeof preset === 'string' ? preset : input).trim()
    if ((!q && !attached) || loading) return
    const sent = attached
    // Recent turns, so follow-up questions ("tell me more") make sense to the server.
    const history = messages
      .filter((m) => !m.error && m.text)
      .slice(-6)
      .map((m) => ({ role: m.role, text: m.text.slice(0, 1500) }))

    setInput('')
    setAttached(null)
    if (fileRef.current) fileRef.current.value = ''
    setMessages((prev) => [...prev, { role: 'user', text: q, attachedUrl: sent?.url }])
    setLoading(true)

    try {
      let res
      if (sent) {
        const form = new FormData()
        form.append('image', sent.file)
        form.append('question', q)
        res = await fetch(`${API}/api/query-with-image`, { method: 'POST', body: form })
      } else {
        res = await fetch(`${API}/api/query`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: q, history }),
        })
      }
      const text = await res.text()
      let data
      try { data = JSON.parse(text) } catch { data = null }
      if (!res.ok) throw new Error((data && data.detail) || 'Query failed')
      if (!data || typeof data.answer !== 'string') throw new Error('Unexpected reply from the server. Check the API address.')

      const sources = data.sources || []
      const docs = [...new Set(sources.filter((s) => s.type === 'text' && s.score >= SOURCE_MIN_SCORE).map((s) => s.source))]
      setMessages((prev) => [...prev, {
        role: 'assistant',
        text: data.answer,
        images: sources.filter((s) => s.type === 'image'),
        songs: sources.filter((s) => s.type === 'audio'),
        docs,
      }])
    } catch (e) {
      const quota = /429|RESOURCE_EXHAUSTED|quota/i.test(e.message || '')
      const msg = e instanceof TypeError
        ? 'Could not reach the server. Please check your connection and try again.'
        : quota
          ? 'The Gemini API daily quota is used up. Please try again later.'
          : e.message
      setMessages((prev) => [...prev, { role: 'assistant', text: msg, error: true }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="chat-window">
      <div className="messages">
        {messages.length === 0 ? (
          <div className="hero">
            <div className="hero-mark" aria-hidden="true">
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
              </svg>
            </div>
            <h2>How can I help you?</h2>
            <p>Ask about your documents, find images by description, or play a song.</p>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s.text} type="button" className="suggestion" onClick={() => send(s.text)}>
                  <span className="s-icon">{s.icon}</span>
                  <span className="s-text">{s.text}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="thread">
            {messages.map((m, i) => <Message key={i} m={m} />)}
            {loading && (
              <div className="msg assistant">
                <div className="avatar">AI</div>
                <div className="bubble"><span className="typing"><i /><i /><i /></span></div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      <div className="composer">
        <div className="composer-inner">
          {attached && (
            <div className="attach-preview">
              <img src={attached.url} alt="to search with" />
              <span>Searching by this image</span>
              <button type="button" onClick={clearAttached} aria-label="Remove image">✕</button>
            </div>
          )}

          <div className="input-bar">
            <input
              ref={fileRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              hidden
              onChange={(e) => attach(e.target.files[0])}
            />
            <button type="button" className="icon-btn" title="Attach an image to find similar ones"
                    aria-label="Attach an image" onClick={() => fileRef.current.click()} disabled={loading}>
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" />
              </svg>
            </button>
            <input
              type="text"
              className="text-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && send()}
              placeholder={attached ? 'Add a question, or just press Send for similar images…' : 'Ask a question about your files…'}
              disabled={loading}
            />
            <button type="button" className="send-btn" aria-label="Send" onClick={() => send()}
                    disabled={loading || (!input.trim() && !attached)}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M22 2L11 13" />
                <path d="M22 2l-7 20-4-9-9-4z" />
              </svg>
            </button>
          </div>

          <div className="composer-foot">
            <span>Answers come only from your uploaded files.</span>
            {messages.length > 0 && (
              <button type="button" className="link-btn" onClick={() => setMessages([])} disabled={loading}>Clear chat</button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
