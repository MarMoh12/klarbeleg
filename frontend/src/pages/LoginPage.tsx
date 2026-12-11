import { type FormEvent, useState } from 'react'

import { useLogin } from '../api/hooks'
import { Button, ErrorNotice, Field, inputClass, Logo } from '../components/ui'
import { Footer } from './LandingPage'

export function LoginPage() {
  const login = useLogin()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const submit = (event: FormEvent) => {
    event.preventDefault()
    login.mutate({ email, password })
  }

  return (
    <div className="flex min-h-dvh flex-col bg-[#eef3fa]">
      <main className="m-auto w-full max-w-md px-4 py-12">
        <Logo />
        <form onSubmit={submit} className="mt-6 grid gap-5 rounded-2xl border border-line bg-white p-6 sm:p-8">
          <h1 className="text-2xl font-bold">Anmelden</h1>
          <Field label="E-Mail-Adresse">
            <input
              type="email"
              required
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Passwort">
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className={inputClass}
            />
          </Field>
          {login.error && <ErrorNotice error={login.error} />}
          <Button type="submit" busy={login.isPending}>
            Anmelden
          </Button>
        </form>
      </main>
      <Footer />
    </div>
  )
}
