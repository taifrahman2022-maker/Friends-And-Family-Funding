import { useEffect, useRef } from 'react'
import { t } from '../i18n/index'

// Full-screen picture viewer: swipe or use the arrow keys to move through a folder's photos.
export default function Lightbox({ items, index, onIndex, onClose }) {
  const touch = useRef(null)
  const item = items[index]
  const count = items.length
  const go = (d) => onIndex((index + d + count) % count)

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
      if (e.key === 'ArrowRight') go(1)
      if (e.key === 'ArrowLeft') go(-1)
    }
    window.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  })

  // load the neighbours early so swiping feels instant
  useEffect(() => {
    ;[index + 1, index - 1].forEach((i) => {
      const n = items[(i + count) % count]
      if (n?.full) new Image().src = n.full
    })
  }, [index, items, count])

  if (!item) return null
  return (
    <div
      className="fixed inset-0 z-[60] flex flex-col bg-brand-900/95 text-white"
      role="dialog"
      aria-modal="true"
      aria-label="Photo viewer"
      onTouchStart={(e) => (touch.current = e.touches[0].clientX)}
      onTouchEnd={(e) => {
        if (touch.current == null) return
        const dx = e.changedTouches[0].clientX - touch.current
        if (Math.abs(dx) > 50) go(dx < 0 ? 1 : -1)
        touch.current = null
      }}
    >
      <div className="flex items-center justify-between gap-3 px-4 py-3">
        <div className="min-w-0">
          <div className="truncate font-semibold">{item.title}</div>
          <div className="text-sm text-brand-200">
            {index + 1} {t("of")}{' '} {count}
            {item.folder ? ` in ${item.folder}` : ''}
          </div>
        </div>
        <div className="flex shrink-0 gap-2">
          <a href={item.full} target="_blank" rel="noreferrer" className="rounded-lg px-3 py-1.5 text-sm ring-1 ring-white/30 hover:bg-white/10">
            {t("Open original")}
          </a>
          <button onClick={onClose} className="rounded-lg px-3 py-1.5 text-sm ring-1 ring-white/30 hover:bg-white/10" aria-label="Close">
            {t("Close")}
          </button>
        </div>
      </div>
      <div className="relative flex min-h-0 flex-1 items-center justify-center px-2 pb-4" onClick={onClose}>
        <img
          key={item.full}
          src={item.full}
          alt={item.title}
          className="max-h-full max-w-full rounded object-contain shadow-2xl"
          onClick={(e) => e.stopPropagation()}
        />
        {count > 1 && (
          <>
            <button
              onClick={(e) => {
                e.stopPropagation()
                go(-1)
              }}
              className="absolute left-2 top-1/2 hidden h-12 w-12 -translate-y-1/2 items-center justify-center rounded-full bg-white/10 text-2xl hover:bg-white/20 sm:flex"
              aria-label="Previous photo"
            >
              ‹
            </button>
            <button
              onClick={(e) => {
                e.stopPropagation()
                go(1)
              }}
              className="absolute right-2 top-1/2 hidden h-12 w-12 -translate-y-1/2 items-center justify-center rounded-full bg-white/10 text-2xl hover:bg-white/20 sm:flex"
              aria-label="Next photo"
            >
              ›
            </button>
          </>
        )}
      </div>
      {count > 1 && (
        <div className="flex gap-1.5 overflow-x-auto px-4 pb-4">
          {items.map((it, i) => (
            <button key={it.id} onClick={() => onIndex(i)} className={`h-14 w-14 shrink-0 overflow-hidden rounded ${i === index ? 'ring-2 ring-marigold-500' : 'opacity-60'}`} aria-label={`Photo ${i + 1}`}>
              <img src={it.thumb} alt="" className="h-full w-full object-cover" loading="lazy" />
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
