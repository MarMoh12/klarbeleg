import { ExternalLink, Mail as MailIcon, Send } from 'lucide-react'
import { type FormEvent, useCallback, useState } from 'react'
import { Link } from 'react-router'

import { type Mail, useConfirmCode, useMails, useRequestCode } from '../api/approvals'
import type { Session } from '../api/client'
import { Turnstile } from '../components/Turnstile'
import { Button, Empty, ErrorNotice, Field, inputClass, Loaded, PageTitle } from '../components/ui'
import { formatMoment } from '../lib/format'

const STATUS: Record<Mail['status'], string> = {
  outbox: 'bg-paper text-muted',
  queued: 'bg-tint text-navy',
  sent: 'bg-ok-tint text-ok',
  failed: 'bg-stop-tint text-stop',
}

export function OutboxPage({ session }: { session: Session }) {
  const mails = useMails()
  return (
    <>
      <PageTitle>Postausgang</PageTitle>
      <p className="mb-6 max-w-2xl text-muted">
        Hier steht jede Mail, die Klarbeleg in dieser Demo erzeugt, etwa die Bitte um Freigabe an die
        Geschäftsführung. Über den Link darin geben Sie die Rechnung frei, wie es der Empfänger am Handy täte.
      </p>
      <RealMail session={session} />
      <Loaded query={mails}>
        {(data) =>
          data.results.length === 0 ? (
            <Empty title="Noch keine Mails">Geben Sie eine Rechnung zur Freigabe, dann erscheint hier die Mail.</Empty>
          ) : (
            <ul className="grid gap-3">
              {data.results.map((mail) => (
                <MailItem key={mail.id} mail={mail} />
              ))}
            </ul>
          )
        }
      </Loaded>
    </>
  )
}

function MailItem({ mail }: { mail: Mail }) {
  const [open, setOpen] = useState(false)
  const path = mail.link ? new URL(mail.link).pathname : ''
  return (
    <li className="rounded-xl border border-line p-4">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
        <div className="min-w-0">
          <p className="font-semibold">{mail.subject}</p>
          <p className="text-sm text-muted">
            An {mail.recipient_name} ({mail.intended_address})
            {mail.address && mail.status !== 'outbox' ? `, zugestellt an ${mail.address}` : ''}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className={`rounded-md px-2 py-1 text-sm font-semibold ${STATUS[mail.status]}`}>{mail.status_label}</span>
          <span className="tabular text-sm text-muted">{formatMoment(mail.created_at)}</span>
        </div>
      </div>
      {mail.error && <p className="mt-2 text-sm font-semibold text-stop">{mail.error}</p>}
      <div className="mt-2 flex flex-wrap gap-x-5">
        {path && (
          <Link to={path} className="inline-flex min-h-10 items-center gap-1.5 font-semibold text-link hover:underline">
            <ExternalLink size={16} aria-hidden />
            Link aus der Mail öffnen
          </Link>
        )}
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
          className="min-h-10 font-semibold text-link hover:underline"
        >
          {open ? 'Text ausblenden' : 'Text anzeigen'}
        </button>
      </div>
      {open && <pre className="mt-2 font-sans whitespace-pre-wrap rounded-lg bg-paper p-4 text-sm">{mail.body}</pre>}
    </li>
  )
}

function RealMail({ session }: { session: Session }) {
  const request = useRequestCode()
  const confirm = useConfirmCode()
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [token, setToken] = useState('')
  const onToken = useCallback((value: string) => setToken(value), [])
  const confirmed = session.workspace?.demo_email
  const needsTurnstile = Boolean(session.turnstile_site_key)

  if (!session.mail_enabled) return null
  if (confirmed) {
    return (
      <p className="mb-6 flex items-center gap-2 rounded-xl bg-ok-tint p-4 font-semibold text-ok">
        <MailIcon size={20} aria-hidden />
        Alle Mails dieser Demo gehen zusätzlich an {confirmed}.
      </p>
    )
  }

  const sendCode = (event: FormEvent) => {
    event.preventDefault()
    request.mutate({ email, turnstile_token: token })
  }
  const sendConfirm = (event: FormEvent) => {
    event.preventDefault()
    confirm.mutate({ email, code })
  }

  return (
    <section className="mb-8 rounded-xl border border-line bg-paper p-5">
      <h2 className="text-lg font-bold">Die Mails wirklich am Handy bekommen</h2>
      <p className="mt-1 max-w-2xl text-muted">
        Geben Sie Ihre eigene Adresse an. Nach der Bestätigung mit einem Code gehen alle Mails dieser Demo an Sie,
        höchstens zehn. Die Adresse wird mit der Demo nach 24 Stunden gelöscht.
      </p>
      {request.isSuccess ? (
        <form onSubmit={sendConfirm} className="mt-4 grid max-w-md gap-3">
          <Field label={`Code aus der Mail an ${email}`}>
            <input
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="\d{6}"
              maxLength={6}
              required
              value={code}
              onChange={(event) => setCode(event.target.value)}
              className={`${inputClass} tabular`}
            />
          </Field>
          {confirm.error && <ErrorNotice error={confirm.error} />}
          <Button type="submit" busy={confirm.isPending}>
            Bestätigen
          </Button>
        </form>
      ) : (
        <form onSubmit={sendCode} className="mt-4 grid max-w-md gap-3">
          <Field label="Ihre Mailadresse">
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className={inputClass}
            />
          </Field>
          {needsTurnstile && <Turnstile siteKey={session.turnstile_site_key} onToken={onToken} />}
          {request.error && <ErrorNotice error={request.error} />}
          <Button type="submit" busy={request.isPending} disabled={needsTurnstile && !token}>
            <Send size={18} aria-hidden />
            Code senden
          </Button>
        </form>
      )}
    </section>
  )
}
