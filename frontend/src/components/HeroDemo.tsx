import { CircleCheck, Copy, ShieldAlert, TimerReset } from 'lucide-react'
import { useEffect, useState } from 'react'

import { formatMoney } from '../lib/format'

type FieldKey = 'supplier' | 'number' | 'date' | 'iban' | 'gross'

const FIELDS: [FieldKey, string][] = [
  ['supplier', 'Lieferant'],
  ['number', 'Rechnungsnummer'],
  ['date', 'Rechnungsdatum'],
  ['iban', 'IBAN'],
  ['gross', 'Rechnungsbetrag'],
]

const dayFrom = (offset: number) => {
  const date = new Date()
  date.setDate(date.getDate() + offset)
  return date
}
const longDay = (offset: number) =>
  dayFrom(offset).toLocaleDateString('de-DE', { day: 'numeric', month: 'long' })
const weekday = (offset: number) => dayFrom(offset).toLocaleDateString('de-DE', { weekday: 'long' })

const VALUES: Record<FieldKey, string> = {
  supplier: 'Ebertswind Rohr und Kupfer',
  number: 'EW-88107',
  date: dayFrom(-7).toLocaleDateString('de-DE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }),
  iban: 'DE68 0000 0000 0000 0044 68',
  gross: formatMoney(2806.70),
}

const CASES = [
  {
    key: 'discount',
    tab: 'Skonto läuft ab',
    icon: TimerReset,
    tone: 'border-check bg-check-tint text-check',
    title: `Bis ${weekday(3)} zahlen und 84,20 € Skonto sichern.`,
    text: 'Die Geschäftsführung bekommt die Rechnung aufs Handy und gibt sie von unterwegs frei.',
    field: 'gross',
  },
  {
    key: 'duplicate',
    tab: 'Doppelte Rechnung',
    icon: Copy,
    tone: 'border-stop bg-stop-tint text-stop',
    title: `Diese Rechnung haben Sie schon am ${longDay(-5)} erhalten.`,
    text: 'Sie ist gesperrt. So wird nichts zweimal bezahlt.',
    field: 'number',
  },
  {
    key: 'fraud',
    tab: 'Falsche Bankverbindung',
    icon: ShieldAlert,
    tone: 'border-stop bg-stop-tint text-stop',
    title: 'Diese IBAN gehört nicht zum bekannten Konto des Lieferanten.',
    text: 'Das kann ein Betrugsversuch sein. Freigeben geht nur noch zu zweit.',
    field: 'iban',
  },
] as const

const prefersCalm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Zeigt auf der Startseite, was mit einer eingehenden Rechnung passiert. */
export function HeroDemo() {
  const [caseIndex, setCaseIndex] = useState(0)
  const [filled, setFilled] = useState(() => (prefersCalm() ? FIELDS.length : 0))
  const [hovered, setHovered] = useState<FieldKey | null>(null)
  const current = CASES[caseIndex] ?? CASES[0]
  const done = filled >= FIELDS.length

  useEffect(() => {
    if (done) return
    const timer = setTimeout(() => setFilled((count) => count + 1), filled === 0 ? 700 : 420)
    return () => clearTimeout(timer)
  }, [filled, done])

  const reading = done ? null : (FIELDS[filled]?.[0] ?? null)
  const active = hovered ?? reading ?? (done ? current.field : null)

  const select = (index: number) => {
    setCaseIndex(index)
    setHovered(null)
    setFilled(prefersCalm() ? FIELDS.length : 0)
  }

  return (
    <div>
      <div role="group" aria-label="Beispiel wählen" className="mb-3 flex flex-wrap gap-2">
        {CASES.map((item, index) => (
          <button
            key={item.key}
            type="button"
            aria-pressed={index === caseIndex}
            onClick={() => select(index)}
            className="min-h-11 rounded-lg px-3.5 font-semibold text-navy hover:bg-white/70 aria-pressed:bg-navy aria-pressed:text-white"
          >
            {item.tab}
          </button>
        ))}
      </div>

      <div className="grid overflow-hidden rounded-2xl border border-line bg-white shadow-[0_24px_60px_-30px_rgb(15_45_87/0.45)] md:grid-cols-2">
        <div className="hidden bg-[#e3e9f2] p-5 sm:block lg:p-7">
          <Paper active={active} />
        </div>

        <div className="flex flex-col p-5 lg:p-7">
          <dl>
            {FIELDS.map(([key, label], index) => (
              <div
                key={key}
                onMouseEnter={() => done && setHovered(key)}
                onMouseLeave={() => setHovered(null)}
                className={`flex min-h-12 items-center justify-between gap-4 rounded-md border-b border-line px-2 transition-colors ${active === key ? 'bg-tint' : ''}`}
              >
                <dt className="text-muted">{label}</dt>
                <dd className="tabular text-right font-semibold">
                  {index < filled ? (
                    <span className="animate-reveal inline-block">{VALUES[key]}</span>
                  ) : (
                    <span className="inline-block h-3.5 w-24 rounded bg-line" />
                  )}
                </dd>
              </div>
            ))}
          </dl>
          <div className="mt-5 min-h-40 sm:min-h-36">
            {done && (
              <div className={`animate-reveal rounded-lg border-l-4 p-4 ${current.tone}`}>
                <p className="flex items-start gap-2.5 text-lg leading-snug font-bold">
                  <current.icon size={22} className="mt-0.5 shrink-0" aria-hidden />
                  {current.title}
                </p>
                <p className="mt-1.5 text-ink">{current.text}</p>
              </div>
            )}
          </div>
          <p className="mt-auto flex items-center gap-2 pt-3 text-sm text-muted">
            <CircleCheck size={16} aria-hidden />
            Beispiel mit erfundenen Firmen und Beträgen
          </p>
        </div>
      </div>
    </div>
  )
}

/** Die Rechnung als Papier. Die gerade gelesene Stelle ist hervorgehoben. */
function Paper({ active }: { active: FieldKey | null }) {
  const spot = (key: FieldKey) =>
    `rounded-sm px-1 -mx-1 transition-colors duration-200 ${active === key ? 'bg-[#bcd4f7] ring-2 ring-[#bcd4f7]' : ''}`
  return (
    <div
      aria-hidden
      className="mx-auto flex h-full max-w-sm flex-col bg-white p-6 text-[0.8rem] leading-relaxed shadow-sm"
    >
      <p className="text-base font-bold">
        <span className={spot('supplier')}>{VALUES.supplier}</span>
      </p>
      <p className="text-muted">Industrieweg 22, 00460 Ebertsau</p>
      <p className="mt-5">
        Haselbrück Gebäudetechnik GmbH
        <br />
        Am Wehr 8, 00120 Talbrück
      </p>
      <p className="mt-5 text-lg font-bold">
        Rechnung <span className={spot('number')}>{VALUES.number}</span>
      </p>
      <p>
        vom <span className={`tabular ${spot('date')}`}>{VALUES.date}</span>
      </p>
      <table className="tabular mt-4 w-full">
        <tbody>
          <PaperRow label="Rohrschellen-Sortiment" value={1155} />
          <PaperRow label="Verbundrohr 16 mm" value={1203.57} />
          <PaperRow label="19 % Umsatzsteuer" value={448.13} />
          <tr className="border-t border-ink font-bold">
            <td className="pt-1.5">Gesamt</td>
            <td className="pt-1.5 text-right">
              <span className={spot('gross')}>{VALUES.gross}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <p className="mt-4">3 % Skonto bei Zahlung innerhalb von 10 Tagen.</p>
      <p className="tabular mt-auto pt-4">
        IBAN <span className={spot('iban')}>{VALUES.iban}</span>
      </p>
    </div>
  )
}

function PaperRow({ label, value }: { label: string; value: number }) {
  return (
    <tr>
      <td className="py-0.5">{label}</td>
      <td className="py-0.5 text-right">{formatMoney(value)}</td>
    </tr>
  )
}
