import { Ban, Info, type LucideIcon, TriangleAlert } from 'lucide-react'
import { Link } from 'react-router'

import type { Schemas } from '../api/client'

type Finding = Schemas['Finding']

const LEVELS: Record<Finding['level'], [LucideIcon, string, string]> = {
  block: [Ban, 'border-stop bg-stop-tint', 'text-stop'],
  warning: [TriangleAlert, 'border-check bg-check-tint', 'text-check'],
  hint: [Info, 'border-link bg-tint', 'text-navy'],
}

/** Ergebnisse der automatischen Prüfung, das Wichtigste zuerst. */
export function Findings({
  findings,
  onShowField,
  showLinks = true,
}: {
  findings: Finding[]
  onShowField: (name: string) => void
  showLinks?: boolean
}) {
  if (findings.length === 0) return null
  return (
    <ul aria-label="Hinweise zur Rechnung" className="mt-5 grid gap-3">
      {findings.map((finding) => {
        const [Icon, box, text] = LEVELS[finding.level]
        return (
          <li key={finding.code} className={`rounded-lg border-l-4 p-4 ${box}`}>
            <p className={`flex items-start gap-2.5 text-lg leading-snug font-bold ${text}`}>
              <Icon size={22} className="mt-0.5 shrink-0" aria-hidden />
              <span>
                <span className="sr-only">{finding.level === 'block' ? 'Gesperrt: ' : finding.level === 'warning' ? 'Warnung: ' : 'Hinweis: '}</span>
                {finding.title}
              </span>
            </p>
            <p className="mt-1 pl-8">{finding.action}</p>
            <div className={`mt-1 flex-wrap gap-x-5 pl-8 ${showLinks ? 'flex' : 'hidden'}`}>
              {finding.field && (
                <button
                  type="button"
                  onClick={() => finding.field && onShowField(finding.field)}
                  className="min-h-10 font-semibold text-link underline-offset-4 hover:underline"
                >
                  Im Beleg zeigen
                </button>
              )}
              {finding.related && (
                <Link
                  to={`/rechnungen/${finding.related}`}
                  className="inline-flex min-h-10 items-center font-semibold text-link underline-offset-4 hover:underline"
                >
                  {finding.code === 'duplicate' ? 'Erste Rechnung öffnen' : 'Andere Rechnung öffnen'}
                </Link>
              )}
            </div>
          </li>
        )
      })}
    </ul>
  )
}
