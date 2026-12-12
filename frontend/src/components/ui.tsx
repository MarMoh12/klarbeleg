import { AlertCircle, LoaderCircle } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

const BUTTON = {
  primary: 'bg-navy text-white hover:bg-navy-deep',
  secondary: 'border border-field bg-white text-ink hover:bg-paper',
  approve: 'bg-ok text-white hover:brightness-95',
}

export function Button({
  variant = 'primary',
  busy = false,
  className = '',
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: keyof typeof BUTTON
  busy?: boolean
}) {
  return (
    <button
      type="button"
      {...props}
      disabled={busy || props.disabled}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 font-semibold transition-colors disabled:opacity-60 ${BUTTON[variant]} ${className}`}
    >
      {busy && <LoaderCircle size={18} className="animate-spin" aria-hidden />}
      {children}
    </button>
  )
}

export function Logo({ className = '' }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2.5 text-xl font-bold tracking-tight ${className}`}>
      <img src="/logo.svg" alt="" className="size-8" />
      Klarbeleg
    </span>
  )
}

export function Loading() {
  return (
    <div role="status" className="flex items-center gap-3 py-16 text-muted">
      <LoaderCircle size={20} className="animate-spin" aria-hidden />
      Wird geladen
    </div>
  )
}

export function ErrorNotice({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <div role="alert" className="my-6 flex items-start gap-3 rounded-lg border border-field p-4">
      <AlertCircle size={20} className="mt-0.5 shrink-0" aria-hidden />
      <div>
        <p>{error.message}</p>
        {onRetry && (
          <button type="button" onClick={onRetry} className="mt-1 font-semibold text-link underline">
            Erneut versuchen
          </button>
        )}
      </div>
    </div>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-field px-6 py-12 text-center">
      <p className="text-lg font-semibold">{title}</p>
      {children && <div className="mt-1 text-muted">{children}</div>}
    </div>
  )
}

interface QueryState<T> {
  data: T | undefined
  error: Error | null
  refetch: () => unknown
}

/** Zeigt je nach Stand der Abfrage Ladeanzeige, Fehler oder Inhalt. */
export function Loaded<T>({
  query,
  children,
}: {
  query: QueryState<T>
  children: (data: T) => ReactNode
}) {
  if (query.data !== undefined) return children(query.data)
  if (query.error) return <ErrorNotice error={query.error} onRetry={() => void query.refetch()} />
  return <Loading />
}

export function PageTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-3xl font-bold">{children}</h1>
      {aside}
    </div>
  )
}

export const inputClass =
  'min-h-11 w-full rounded-lg border border-field bg-white px-3 text-ink placeholder:text-muted'

export function Field({
  label,
  error,
  children,
}: {
  label: string
  error?: string | undefined
  children: ReactNode
}) {
  return (
    <label className="block">
      <span className="mb-1 block font-semibold">{label}</span>
      {children}
      {error && (
        <span role="alert" className="mt-1 block text-sm font-medium text-stop">
          {error}
        </span>
      )}
    </label>
  )
}
