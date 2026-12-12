import { useEffect, useRef } from 'react'

declare global {
  interface Window {
    turnstile?: {
      render: (element: HTMLElement, options: Record<string, unknown>) => string
      remove: (id: string) => void
    }
  }
}

const SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'

/** Bot-Schutz von Cloudflare. Wird nur geladen, wenn er gebraucht wird. */
export function Turnstile({ siteKey, onToken }: { siteKey: string; onToken: (token: string) => void }) {
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let widget: string | undefined
    const render = () => {
      if (box.current && window.turnstile) {
        widget = window.turnstile.render(box.current, { sitekey: siteKey, language: 'de', callback: onToken })
      }
    }
    if (window.turnstile) render()
    else {
      const script = document.createElement('script')
      script.src = SCRIPT
      script.async = true
      script.onload = render
      document.head.appendChild(script)
    }
    return () => {
      if (widget) window.turnstile?.remove(widget)
    }
  }, [siteKey, onToken])

  return <div ref={box} />
}
