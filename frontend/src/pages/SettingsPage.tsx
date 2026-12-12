import { Trash2 } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import { ApiError } from '../api/client'
import { useCreateRule, useDeleteRule, useRules } from '../api/approvals'
import { useUsers } from '../api/hooks'
import { Button, ErrorNotice, Field, inputClass, Loaded, PageTitle } from '../components/ui'
import { formatMoney } from '../lib/format'
import { parseAmount } from '../lib/forms'

export function SettingsPage() {
  const rules = useRules()
  const remove = useDeleteRule()
  return (
    <>
      <PageTitle>Einstellungen</PageTitle>
      <section>
        <h2 className="text-xl font-bold">Freigaberegeln</h2>
        <p className="mt-1 mb-4 max-w-2xl text-muted">
          Wer welche Rechnung freigibt, richtet sich nach dem Bruttobetrag. Passen mehrere Regeln, müssen alle
          Genannten freigeben. Niemand gibt frei, was er selbst erfasst hat. Bei einer neuen IBAN prüfen immer zwei
          Personen.
        </p>
        <Loaded query={rules}>
          {(data) => (
            <ul className="divide-y divide-line rounded-xl border border-line">
              {data.map((rule) => (
                <li key={rule.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                  <span>
                    <span className="tabular font-semibold">
                      {rule.max_amount
                        ? `${formatMoney(rule.min_amount)} bis ${formatMoney(rule.max_amount)}`
                        : `ab ${formatMoney(rule.min_amount)}`}
                    </span>
                    : {rule.approver_name}
                  </span>
                  <button
                    type="button"
                    onClick={() => remove.mutate(rule.id)}
                    aria-label={`Regel für ${rule.approver_name} löschen`}
                    className="rounded-md p-2 text-muted hover:bg-paper hover:text-ink"
                  >
                    <Trash2 size={18} aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Loaded>
        {remove.error && <ErrorNotice error={remove.error} />}
        <AddRule />
      </section>
    </>
  )
}

function AddRule() {
  const users = useUsers()
  const create = useCreateRule()
  const [low, setLow] = useState('')
  const [high, setHigh] = useState('')
  const [approver, setApprover] = useState('')
  const [invalid, setInvalid] = useState('')
  const errors = create.error instanceof ApiError ? create.error.fields : {}

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const min = parseAmount(low || '0')
    const max = parseAmount(high)
    if (min === undefined || min === null || max === undefined) {
      setInvalid('Bitte Beträge wie 500 oder 1.000,00 eingeben.')
      return
    }
    setInvalid('')
    create.mutate(
      { min_amount: min, max_amount: max, approver },
      {
        onSuccess: () => {
          setLow('')
          setHigh('')
          setApprover('')
        },
      },
    )
  }

  return (
    <form onSubmit={submit} className="mt-5 grid gap-3 rounded-xl bg-paper p-5 sm:grid-cols-[1fr_1fr_1.5fr_auto] sm:items-end">
      <Field label="Ab Betrag" error={errors['min_amount']}>
        <input inputMode="decimal" value={low} onChange={(event) => setLow(event.target.value)} placeholder="0" className={inputClass} />
      </Field>
      <Field label="Bis Betrag (leer: ohne Grenze)" error={errors['max_amount']}>
        <input inputMode="decimal" value={high} onChange={(event) => setHigh(event.target.value)} className={inputClass} />
      </Field>
      <Field label="Gibt frei" error={errors['approver']}>
        <select required value={approver} onChange={(event) => setApprover(event.target.value)} className={inputClass}>
          <option value="">Bitte wählen</option>
          {users.data
            ?.filter((user) => user.is_active)
            .map((user) => (
              <option key={user.id} value={user.id}>
                {user.full_name}
              </option>
            ))}
        </select>
      </Field>
      <Button type="submit" busy={create.isPending}>
        Regel hinzufügen
      </Button>
      {invalid && <p role="alert" className="font-medium text-stop sm:col-span-4">{invalid}</p>}
    </form>
  )
}
