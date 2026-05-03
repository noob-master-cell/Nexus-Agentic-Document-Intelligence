import { useState, useRef, useCallback } from 'react'
import { createPortal } from 'react-dom'
import { Info } from 'lucide-react'

/**
 * A tooltip that renders via a portal with position:fixed,
 * so it escapes any overflow:hidden/auto ancestors.
 */
export default function Tip({ text }) {
  const [visible, setVisible] = useState(false)
  const [coords, setCoords] = useState({ top: 0, left: 0 })
  const iconRef = useRef(null)
  const hideTimer = useRef(null)

  const show = useCallback(() => {
    clearTimeout(hideTimer.current)
    if (!iconRef.current) return
    const rect = iconRef.current.getBoundingClientRect()

    // Prefer showing below the icon
    let top = rect.bottom + 8
    let left = rect.left + rect.width / 2

    // Clamp horizontally: keep 8px from edges
    const bubbleWidth = 220
    const halfBubble = bubbleWidth / 2
    if (left - halfBubble < 8) left = 8 + halfBubble
    if (left + halfBubble > window.innerWidth - 8) left = window.innerWidth - 8 - halfBubble

    // If it would go below viewport, show above instead
    if (top + 60 > window.innerHeight) {
      top = rect.top - 8
    }

    setCoords({ top, left })
    setVisible(true)
  }, [])

  const hide = useCallback(() => {
    hideTimer.current = setTimeout(() => setVisible(false), 80)
  }, [])

  return (
    <>
      <span
        ref={iconRef}
        className="inline-flex items-center ml-1 cursor-help"
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={hide}
      >
        <Info size={13} className="text-txt-3 hover:text-txt-2 transition-colors" strokeWidth={2} />
      </span>
      {visible && createPortal(
        <div
          style={{
            position: 'fixed',
            top: coords.top,
            left: coords.left,
            transform: 'translateX(-50%)',
            zIndex: 9999,
          }}
          onMouseEnter={() => clearTimeout(hideTimer.current)}
          onMouseLeave={hide}
        >
          <div
            style={{
              padding: '8px 12px',
              background: '#18181B',
              color: '#fff',
              fontSize: '0.72rem',
              fontWeight: 450,
              lineHeight: 1.45,
              borderRadius: 8,
              maxWidth: 230,
              textAlign: 'left',
              boxShadow: '0 4px 20px rgba(0,0,0,0.15), 0 1px 4px rgba(0,0,0,0.1)',
              animation: 'tipFadeIn 0.12s ease-out',
            }}
          >
            {text}
          </div>
        </div>,
        document.body
      )}
    </>
  )
}
