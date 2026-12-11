import { UserPlus } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import { ApiError, type Role, type Schemas } from '../api/client'
import { useCreateUser, useUpdateUser, useUsers } from '../api/hooks'
import { Dialog } from '../components/Dialog'
import { Button, ErrorNotice, Field, inputClass, Loaded, PageTitle } from '../components/ui'

const ROLES: [Role, string][] = [
  ['accounting', 'Buchhaltung'],
  ['approver', 'Freigabe'],
  ['admin', 'Administration'],
]

export function UsersPage({ demo, ownId }: { demo: boolean; ownId: string }) {
  const users = useUsers()
  const update = useUpdateUser()
  const [adding, setAdding] = useState(false)

  return (
    <>
      <PageTitle
        aside={
          <Button onClick={() => setAdding(true)}>
            <UserPlus size={18} aria-hidden />
            Person hinzufügen
          </Button>
        }
      >
        Benutzer
      </PageTitle>
      {update.error && (
        <ErrorNotice
          error={
            update.error instanceof ApiError && update.error.fields['role']
              ? new Error(update.error.fields['role'])
              : update.error
          }
        />
      )}
      <Loaded query={users}>
        {(data) => (
          <ul className="divide-y divide-line rounded-xl border border-line">
            {data.map((user) => (
              <UserRow
                key={user.id}
                user={user}
                isSelf={user.id === ownId}
                busy={update.isPending}
                onChange={(changes) => update.mutate({ id: user.id, ...changes })}
              />
            ))}
          </ul>
        )}
      </Loaded>
      {adding && <AddUser demo={demo} onClose={() => setAdding(false)} />}
    </>
  )
}

function UserRow({
  user,
  isSelf,
  busy,
  onChange,
}: {
  user: Schemas['ManagedUser']
  isSelf: boolean
  busy: boolean
  onChange: (changes: { role?: Role; is_active?: boolean }) => void
}) {
  return (
    <li className="grid gap-3 px-5 py-4 md:grid-cols-[1fr_13rem_9rem] md:items-center">
      <div className="min-w-0">
        <p className="font-semibold">
          {user.full_name}
          {isSelf && <span className="font-normal text-muted"> (Sie)</span>}
          {!user.is_active && <span className="font-normal text-muted"> (gesperrt)</span>}
        </p>
        <p className="truncate text-sm text-muted">
          {[user.job_title, user.email].filter(Boolean).join(', ')}
        </p>
      </div>
      <select
        aria-label={`Rolle von ${user.full_name}`}
        value={user.role}
        disabled={busy || isSelf}
        onChange={(event) => onChange({ role: event.target.value as Role })}
        className={inputClass}
      >
        {ROLES.map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
      {!isSelf && (
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => onChange({ is_active: !user.is_active })}
          aria-label={`${user.full_name} ${user.is_active ? 'sperren' : 'entsperren'}`}
        >
          {user.is_active ? 'Sperren' : 'Entsperren'}
        </Button>
      )}
    </li>
  )
}

const EMPTY = {
  first_name: '',
  last_name: '',
  email: '',
  job_title: '',
  role: 'approver' as Role,
  password: '',
}

function AddUser({ demo, onClose }: { demo: boolean; onClose: () => void }) {
  const create = useCreateUser()
  const [form, setForm] = useState(EMPTY)
  const errors = create.error instanceof ApiError ? create.error.fields : {}

  const bind = (key: keyof typeof EMPTY) => ({
    value: form[key],
    className: inputClass,
    onChange: (event: { target: { value: string } }) =>
      setForm((current) => ({ ...current, [key]: event.target.value })),
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const { password, ...rest } = form
    create.mutate(demo ? rest : { ...rest, password }, { onSuccess: onClose })
  }

  return (
    <Dialog title="Person hinzufügen" onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Vorname" error={errors['first_name']}>
            <input required maxLength={150} {...bind('first_name')} />
          </Field>
          <Field label="Nachname" error={errors['last_name']}>
            <input required maxLength={150} {...bind('last_name')} />
          </Field>
        </div>
        <Field label="E-Mail-Adresse" error={errors['email']}>
          <input type="email" required maxLength={150} {...bind('email')} />
        </Field>
        <Field label="Funktion (freiwillig)" error={errors['job_title']}>
          <input maxLength={100} {...bind('job_title')} />
        </Field>
        <Field label="Rolle" error={errors['role']}>
          <select {...bind('role')}>
            {ROLES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        {demo ? (
          <p className="text-sm text-muted">
            In der Demo wird keine Mail verschickt. Die Person erscheint sofort oben in der Auswahl.
          </p>
        ) : (
          <Field label="Startpasswort (mindestens 10 Zeichen)" error={errors['password']}>
            <input
              type="password"
              required
              minLength={10}
              autoComplete="new-password"
              {...bind('password')}
            />
          </Field>
        )}
        {create.error && <ErrorNotice error={create.error} />}
        <div className="flex flex-wrap justify-end gap-3">
          <Button variant="secondary" onClick={onClose}>
            Abbrechen
          </Button>
          <Button type="submit" busy={create.isPending}>
            Hinzufügen
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
