import { Trash2 } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, ApiError, type Schemas, unwrap } from '../api/client'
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
      <CompanySettings />
    </>
  )
}

const MONTHS = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember']

function CompanySettings() {
  const client = useQueryClient()
  const settings = useQuery({ queryKey: ['company'], queryFn: () => unwrap(api.GET('/api/company/')) })
  const save = useMutation({
    mutationFn: (body: Schemas['PatchedCompanySettingsRequest']) => unwrap(api.PATCH('/api/company/', { body })),
    onSuccess: (data) => {
      client.setQueryData(['company'], data)
      void client.invalidateQueries({ queryKey: ['exports'] })
    },
  })
  return (
    <section className="mt-12">
      <h2 className="text-xl font-bold">Export im DATEV-Format</h2>
      <p className="mt-1 mb-4 max-w-2xl text-muted">Diese Angaben bekommen Sie von Ihrem Steuerberater.</p>
      <Loaded query={settings}>{(data) => <CompanyForm key={JSON.stringify(data)} data={data} save={save} />}</Loaded>
    </section>
  )
}

function CompanyForm({
  data,
  save,
}: {
  data: Schemas['CompanySettings']
  save: ReturnType<typeof useMutation<Schemas['CompanySettings'], Error, Schemas['PatchedCompanySettingsRequest']>>
}) {
  const [form, setForm] = useState({
    datev_consultant: String(data.datev_consultant ?? ''),
    datev_client: String(data.datev_client ?? ''),
    datev_chart: data.datev_chart,
    datev_account_length: String(data.datev_account_length),
    fiscal_year_start_month: String(data.fiscal_year_start_month),
    datev_tax_key_19: data.datev_tax_key_19,
    datev_tax_key_7: data.datev_tax_key_7,
  })
  const errors = save.error instanceof ApiError ? save.error.fields : {}
  const bind = (key: keyof typeof form) => ({
    value: form[key],
    className: inputClass,
    onChange: (event: { target: { value: string } }) => setForm((current) => ({ ...current, [key]: event.target.value })),
  })
  const submit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate({
      datev_consultant: form.datev_consultant ? Number(form.datev_consultant) : null,
      datev_client: form.datev_client ? Number(form.datev_client) : null,
      datev_chart: form.datev_chart,
      datev_account_length: Number(form.datev_account_length),
      fiscal_year_start_month: Number(form.fiscal_year_start_month),
      datev_tax_key_19: form.datev_tax_key_19,
      datev_tax_key_7: form.datev_tax_key_7,
    })
  }
  return (
    <form onSubmit={submit} className="grid max-w-3xl gap-4 sm:grid-cols-2">
      <Field label="Beraternummer" error={errors['datev_consultant']}>
        <input inputMode="numeric" {...bind('datev_consultant')} />
      </Field>
      <Field label="Mandantennummer" error={errors['datev_client']}>
        <input inputMode="numeric" {...bind('datev_client')} />
      </Field>
      <Field label="Kontenrahmen" error={errors['datev_chart']}>
        <select {...bind('datev_chart')}>
          <option value="03">SKR03</option>
          <option value="04">SKR04</option>
        </select>
      </Field>
      <Field label="Länge der Sachkonten" error={errors['datev_account_length']}>
        <input inputMode="numeric" {...bind('datev_account_length')} />
      </Field>
      <Field label="Beginn des Wirtschaftsjahres" error={errors['fiscal_year_start_month']}>
        <select {...bind('fiscal_year_start_month')}>
          {MONTHS.map((month, index) => (
            <option key={month} value={index + 1}>
              {month}
            </option>
          ))}
        </select>
      </Field>
      <div className="grid grid-cols-2 gap-4">
        <Field label="BU-Schlüssel 19 %" error={errors['datev_tax_key_19']}>
          <input inputMode="numeric" {...bind('datev_tax_key_19')} />
        </Field>
        <Field label="BU-Schlüssel 7 %" error={errors['datev_tax_key_7']}>
          <input inputMode="numeric" {...bind('datev_tax_key_7')} />
        </Field>
      </div>
      {save.error && !Object.keys(errors).some((key) => key !== 'detail') && <ErrorNotice error={save.error} />}
      <div className="flex items-center gap-4 sm:col-span-2">
        <Button type="submit" busy={save.isPending}>
          Speichern
        </Button>
        {save.isSuccess && <span role="status" className="font-semibold text-navy">Gespeichert</span>}
      </div>
    </form>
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
