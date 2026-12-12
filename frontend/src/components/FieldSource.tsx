import { FileCheck2, PenLine, Sparkles } from 'lucide-react'

import type { FieldInfo } from '../api/invoices'

const SOURCES = {
  einvoice: [FileCheck2, 'E-Rechnung'],
  ai: [Sparkles, 'KI'],
  human: [PenLine, 'Von Hand'],
} as const

/** Woher ein Wert stammt und wie sicher er ist. */
export function FieldSource({ field }: { field: FieldInfo }) {
  if (field.status === 'missing') {
    return <span className="rounded bg-check-tint px-1.5 text-xs font-semibold text-check">Nicht gefunden</span>
  }
  if (field.status === 'check') {
    return <span className="rounded bg-check-tint px-1.5 text-xs font-semibold text-check">Bitte prüfen</span>
  }
  if (!field.source) return null
  const [Icon, label] = SOURCES[field.source]
  return (
    <span className="inline-flex shrink-0 items-center gap-1 text-xs whitespace-nowrap text-muted">
      <Icon size={13} aria-hidden />
      {label}
    </span>
  )
}
