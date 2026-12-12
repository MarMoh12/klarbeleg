import { CircleCheck, Clock, MessageCircleQuestion, XCircle } from 'lucide-react'

import { formatMoment } from '../lib/format'

interface Step {
  approver_name: string
  approver_title: string
  status: 'pending' | 'approved' | 'rejected' | 'queried'
  status_label: string
  reason: string
  comment: string
  decided_at: string | null
}

const ICONS = {
  pending: [Clock, 'text-muted'],
  approved: [CircleCheck, 'text-ok'],
  rejected: [XCircle, 'text-stop'],
  queried: [MessageCircleQuestion, 'text-check'],
} as const

/** Wer freigeben muss und wie weit es ist. */
export function ApprovalSteps({ steps }: { steps: Step[] }) {
  if (steps.length === 0) return null
  return (
    <section className="mt-9">
      <h2 className="mb-3 text-xl font-bold">Freigabe</h2>
      <ul className="grid gap-2">
        {steps.map((step, index) => {
          const [Icon, color] = ICONS[step.status]
          return (
            <li key={index} className="flex items-start gap-3 rounded-lg border border-line p-3">
              <Icon size={22} className={`mt-0.5 shrink-0 ${color}`} aria-hidden />
              <div className="min-w-0">
                <p className="font-semibold">
                  {step.approver_name}
                  {step.approver_title && <span className="font-normal text-muted">, {step.approver_title}</span>}
                </p>
                <p className="text-sm text-muted">
                  {step.status_label}
                  {step.decided_at ? ` am ${formatMoment(step.decided_at)}` : ''}
                  {step.status === 'pending' && step.reason && step.reason !== 'laut Freigaberegel' ? ` (${step.reason})` : ''}
                </p>
                {step.comment && <p className="mt-1 rounded bg-paper p-2">{step.comment}</p>}
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
