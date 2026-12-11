import { X } from 'lucide-react'
import { type ReactNode, useEffect, useId, useRef } from 'react'

/** Fenster über der Seite. Der Browser kümmert sich um Fokus und Escape-Taste. */
export function Dialog({
  title,
  onClose,
  children,
}: {
  title: string
  onClose: () => void
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-xl bg-white p-6 text-base text-ink backdrop:bg-navy-deep/60"
    >
      <div className="mb-3 flex items-start justify-between gap-4">
        <h2 id={titleId} className="text-xl font-bold">
          {title}
        </h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Schließen"
          className="-m-2 rounded-md p-2 hover:bg-paper"
        >
          <X size={20} aria-hidden />
        </button>
      </div>
      {children}
    </dialog>
  )
}
