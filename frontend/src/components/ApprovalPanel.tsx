import { Check, MessageCircleQuestion, X } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import type { Decision } from '../api/approvals'
import { formatMoney } from '../lib/format'
import { Dialog } from './Dialog'
import { Button, ErrorNotice, inputClass } from './ui'

const QUESTIONS: Record<Decision, [string, string, string]> = {
  approve: ['Rechnung freigeben?', 'Ja, freigeben', ''],
  query: ['Rückfrage an die Buchhaltung', 'Rückfrage senden', 'Was soll geklärt werden?'],
  reject: ['Rechnung ablehnen', 'Ablehnen', 'Warum wird die Rechnung nicht bezahlt?'],
}

/** Entscheidung über eine Freigabe. Jede Entscheidung wird noch einmal bestätigt. */
export function ApprovalPanel({
  supplier,
  amount,
  busy,
  error,
  onDecide,
}: {
  supplier: string
  amount: string | null | undefined
  busy: boolean
  error: Error | null
  onDecide: (decision: Decision, comment: string, done: () => void) => void
}) {
  const [decision, setDecision] = useState<Decision | null>(null)
  const [comment, setComment] = useState('')
  const close = () => {
    setDecision(null)
    setComment('')
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (decision) onDecide(decision, comment, close)
  }

  return (
    <section aria-label="Ihre Entscheidung" className="mt-6 rounded-xl border-2 border-navy p-4 sm:p-5">
      <h2 className="text-lg font-bold">Ihre Freigabe ist gefragt</h2>
      <div className="mt-3 grid gap-3 sm:grid-cols-[1.4fr_1fr_1fr]">
        <button
          type="button"
          onClick={() => setDecision('approve')}
          className="inline-flex min-h-14 items-center justify-center gap-2 rounded-lg bg-ok px-4 text-lg font-bold text-white hover:brightness-95"
        >
          <Check size={22} aria-hidden />
          Freigeben
        </button>
        <Button variant="secondary" className="min-h-14" onClick={() => setDecision('query')}>
          <MessageCircleQuestion size={19} aria-hidden />
          Rückfrage
        </Button>
        <Button variant="secondary" className="min-h-14" onClick={() => setDecision('reject')}>
          <X size={19} aria-hidden />
          Ablehnen
        </Button>
      </div>

      {decision && (
        <Dialog title={QUESTIONS[decision][0]} onClose={close}>
          <form onSubmit={submit} className="grid gap-4">
            {decision === 'approve' ? (
              <p className="text-lg">
                <span className="tabular font-bold">{formatMoney(amount)}</span> an {supplier} zur Zahlung freigeben.
              </p>
            ) : (
              <label className="block">
                <span className="mb-1 block font-semibold">{QUESTIONS[decision][2]}</span>
                <textarea
                  required
                  rows={3}
                  maxLength={2000}
                  value={comment}
                  onChange={(event) => setComment(event.target.value)}
                  className={`${inputClass} py-2`}
                />
              </label>
            )}
            {error && <ErrorNotice error={error} />}
            <div className="flex flex-wrap justify-end gap-3">
              <Button variant="secondary" onClick={close}>
                Abbrechen
              </Button>
              <Button type="submit" busy={busy} variant={decision === 'approve' ? 'approve' : 'primary'}>
                {QUESTIONS[decision][1]}
              </Button>
            </div>
          </form>
        </Dialog>
      )}
    </section>
  )
}
