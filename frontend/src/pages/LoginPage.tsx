import { useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { errorMessage } from '../api/errors'
import { useAuth } from '../auth/AuthContext'
import { Button, Card, ErrorBanner, Field, Input } from '../components/ui'

export function LoginPage() {
  const { user, login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [tenantSlug, setTenantSlug] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/" replace />

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await login({
        email: email.trim(),
        password,
        tenant_slug: tenantSlug.trim() || null,
      })
    } catch (err) {
      setError(errorMessage(err, 'Неверный email или пароль'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-dvh items-center justify-center p-4 pt-[max(1rem,env(safe-area-inset-top))] pb-[max(1rem,env(safe-area-inset-bottom))]">
      <Card className="w-full max-w-md">
        <p className="text-xs uppercase tracking-[0.25em] text-teal-300">VisionGuard AI</p>
        <h1 className="mt-2 text-2xl font-semibold text-white">Вход в панель</h1>
        <p className="mt-2 text-sm text-slate-400">Коммерческая система видеонаблюдения для объектов с уже установленными камерами.</p>
        <form className="mt-6 space-y-3" onSubmit={(event) => void handleSubmit(event)}>
          {error ? <ErrorBanner message={error} /> : null}
          <Field label="Email">
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" required />
          </Field>
          <Field label="Пароль">
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </Field>
          <Field label="Код компании (необязательно)">
            <Input value={tenantSlug} onChange={(e) => setTenantSlug(e.target.value)} placeholder="example-company" />
          </Field>
          <Button type="submit" className="w-full" disabled={busy}>
            {busy ? 'Вход…' : 'Войти'}
          </Button>
        </form>
      </Card>
    </div>
  )
}
