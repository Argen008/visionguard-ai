import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import { useAuth } from '../auth/AuthContext'
import { Badge, Button, Card, EmptyState, ErrorBanner, Field, Input, Modal, Spinner } from '../components/ui'

export function TenantsPage() {
  const { refreshTenants, selectTenant } = useAuth()
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const [slug, setSlug] = useState('')
  const [timezone, setTimezone] = useState('Asia/Bishkek')
  const [formError, setFormError] = useState<string | null>(null)
  const tenantsQuery = useQuery({ queryKey: ['tenants'], queryFn: () => api.listTenants({ page_size: 100 }) })

  const createMutation = useMutation({
    mutationFn: () => api.createTenant({ name, slug, timezone, retention_days: 30 }),
    onSuccess: async (tenant) => {
      setOpen(false)
      selectTenant(tenant.id)
      await queryClient.invalidateQueries({ queryKey: ['tenants'] })
      await refreshTenants()
    },
    onError: (err) => setFormError(errorMessage(err)),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    createMutation.mutate()
  }

  const tenants = tenantsQuery.data?.items ?? []

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold text-white">Компании</h2>
          <p className="text-sm text-slate-400">Управление тенантами доступно только суперадмину.</p>
        </div>
        <Button onClick={() => setOpen(true)}>Создать компанию</Button>
      </div>
      <Card>
        {tenantsQuery.isLoading ? <Spinner /> : null}
        {tenantsQuery.error ? <ErrorBanner message={errorMessage(tenantsQuery.error)} /> : null}
        {tenants.length === 0 && !tenantsQuery.isLoading ? <EmptyState title="Компании ещё не созданы" /> : null}
        {tenants.map((tenant) => (
          <div key={tenant.id} className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 py-3 first:border-t-0">
            <div>
              <p className="text-white">{tenant.name}</p>
              <p className="text-xs text-slate-400">
                {tenant.slug} · {tenant.timezone}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Badge tone={tenant.is_active ? 'ok' : 'danger'}>{tenant.is_active ? 'Активна' : 'Отключена'}</Badge>
              <Button variant="secondary" onClick={() => selectTenant(tenant.id)}>
                Открыть
              </Button>
            </div>
          </div>
        ))}
      </Card>
      <Modal title="Новая компания" open={open} onClose={() => setOpen(false)}>
        <form className="space-y-3" onSubmit={handleSubmit}>
          {formError ? <ErrorBanner message={formError} /> : null}
          <Field label="Название">
            <Input value={name} onChange={(e) => setName(e.target.value)} required />
          </Field>
          <Field label="Slug">
            <Input value={slug} onChange={(e) => setSlug(e.target.value)} required />
          </Field>
          <Field label="Часовой пояс">
            <Input value={timezone} onChange={(e) => setTimezone(e.target.value)} required />
          </Field>
          <Button type="submit" disabled={createMutation.isPending}>
            Создать
          </Button>
        </form>
      </Modal>
    </div>
  )
}
