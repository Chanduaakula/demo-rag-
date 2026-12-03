import { useEffect } from 'react'
import './Lightbox.css'

// Full-size image viewer. `items` is a list of { src, name }; `index` is the one on show.
export default function Lightbox({ items, index, onClose, onNav }) {
  const item = items[index]

  useEffect(() => {
    function onKey(e) {
      if (e.key === 'Escape') onClose()
      else if (e.key === 'ArrowRight' && index < items.length - 1) onNav(index + 1)
      else if (e.key === 'ArrowLeft' && index > 0) onNav(index - 1)
    }
    window.addEventListener('keydown', onKey)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = prev
    }
  }, [index, items.length, onClose, onNav])

  if (!item) return null

  return (
    <div className="lb-backdrop" role="dialog" aria-modal="true" aria-label={item.name} onClick={onClose}>
      <div className="lb-bar" onClick={(e) => e.stopPropagation()}>
        <div className="lb-title" title={item.name}>
          {item.name}
          {items.length > 1 && <span className="lb-count">{index + 1} / {items.length}</span>}
        </div>
        <div className="lb-actions">
          <a className="lb-btn" href={item.src} download={item.name} title="Download" aria-label="Download">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><path d="M7 10l5 5 5-5" /><path d="M12 15V3" />
            </svg>
          </a>
          <button type="button" className="lb-btn" onClick={onClose} title="Close (Esc)" aria-label="Close">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M18 6L6 18" /><path d="M6 6l12 12" />
            </svg>
          </button>
        </div>
      </div>

      {index > 0 && (
        <button type="button" className="lb-nav prev" aria-label="Previous image"
                onClick={(e) => { e.stopPropagation(); onNav(index - 1) }}>‹</button>
      )}

      <img className="lb-img" src={item.src} alt={item.name} onClick={(e) => e.stopPropagation()} />

      {index < items.length - 1 && (
        <button type="button" className="lb-nav next" aria-label="Next image"
                onClick={(e) => { e.stopPropagation(); onNav(index + 1) }}>›</button>
      )}
    </div>
  )
}
