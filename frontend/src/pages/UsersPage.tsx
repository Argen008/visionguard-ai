import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import type { Role, User } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { Badge, Button, Card, EmptyState, ErrorBanner, Field, Input, Modal, Select, Spinner } from '../components/ui'
import { ROLE_LABELS } from '../lib/labels'

export function UsersPage() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<User | null>(null)
  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<Role>('operator')
  const [formError, setFormError] = useState<string | null>(null)

  const usersQuery = useQuery({ queryKey: ['users'], queryFn: () => api.listUsers({ page_size: 100 }) })

  function startCreate() {
    setEditing(null)
    setEmail('')
    setFullName('')
    setPassword('')
    setRole('operator')
    setFormError(null)
    setOpen(true)
  }

  function startEdit(item: User) {
    setEditing(item)
    setEmail(item.email)
    setFullName(item.full_name)
    setPassword('')
    setRole(item.role)
    setFormError(null)
    setOpen(true)
  }

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (editing) {
        return api.updateUser(editing.id, {
          email,
          full_name: fullName,
          role,
          password: password || undefined,
        })
      }
      return api.createUser({ email, password, full_name: fullName, role })
    },
    onSuccess: async () => {
      setOpen(false)
      await queryClient.invalidateQueries({ queryKey: ['users'] })
    },
    onError: (err) => setFormError(errorMessage(err)),
  })

  const disableMutation = useMutation({
    mutationFn: (userId: string) => api.deleteUser(userId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['users'] })
    },
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    saveMutation.mutate()
  }

  const users = usersQuery.data?.items ?? []
  const roles: Role[] = user?.role === 'superadmin' ? ['company_admin', 'operator', 'viewer'] : ['company_admin', 'operator', 'viewer']

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold text-white">Пользователи</h2>
          <p className="text-sm text-slate-400">Роли ограничивают действия в интерфейсе; сервер остаётся источником авторизации.</p>
        </div>
        <Button onClick={startCreate}>Добавить пользователя</Button>
      </div>
      <Card>
        {usersQuery.isLoading ? <Spinner /> : null}
        {usersQuery.error ? <ErrorBanner message={errorMessage(usersQuery.error)} /> : null}
        {users.length === 0 && !usersQuery.isLoading ? <EmptyState title="Пользователи не найдены" /> : null}
        {users.length > 0 ? (
          <>
            <div className="space-y-3 md:hidden">
              {users.map((item) => (
                <article key={item.id} className="rounded-xl border border-slate-700 bg-slate-950/40 p-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate font-medium text-white">{item.full_name}</p>
                      <p className="truncate text-xs text-slate-400">{item.email}</p>
                      <p className="mt-1 text-sm text-slate-300">{ROLE_LABELS[item.role]}</p>
                    </div>
                    <Badge tone={item.is_active ? 'ok' : 'danger'}>{item.is_active ? 'Активен' : 'Отключён'}</Badge>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button variant="secondary" onClick={() => startEdit(item)}>
                      Изменить
                    </Button>
                    {item.is_active ? (
                      <Button variant="danger" onClick={() => disableMutation.mutate(item.id)}>
                        Отключить
                      </Button>
                    ) : null}
                  </div>
                </article>
              ))}
            </div>
            <div className="hidden overflow-x-auto md:block">
              <table className="min-w-full text-left text-sm">
                <thead className="text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Имя</th>
                    <th className="px-3 py-2">Email</th>
                    <th className="px-3 py-2">Роль</th>
                    <th className="px-3 py-2">Статус</th>
                    <th className="px-3 py-2">Действия</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((item) => (
                    <tr key={item.id} className="border-t border-slate-800">
                      <td className="px-3 py-2">{item.full_name}</td>
                      <td className="px-3 py-2">{item.email}</td>
                      <td className="px-3 py-2">{ROLE_LABELS[item.role]}</td>
                      <td className="px-3 py-2">
                        <Badge tone={item.is_active ? 'ok' : 'danger'}>{item.is_active ? 'Активен' : 'Отключён'}</Badge>
                      </td>
                      <td className="px-3 py-2">
                        <div className="flex gap-2">
                          <Button variant="secondary" onClick={() => startEdit(item)}>
                            Изменить
                          </Button>
                          {item.is_active ? (
                            <Button variant="danger" onClick={() => disableMutation.mutate(item.id)}>
                              Отключить
                            </Button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </Card>
      <Modal title={editing ? 'Редактирование пользователя' : 'Новый пользователь'} open={open} onClose={() => setOpen(false)}>
        <form className="space-y-3" onSubmit={handleSubmit}>
          {formError ? <ErrorBanner message={formError} /> : null}
          <Field label="ФИО">
            <Input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
          </Field>
          <Field label="Email">
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </Field>
          <Field label={editing ? 'Новый пароль (необязательно)' : 'Пароль'}>
            <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required={!editing} />
          </Field>
          <Field label="Роль">
            <Select value={role} onChange={(e) => setRole(e.target.value as Role)}>
              {roles.map((item) => (
                <option key={item} value={item}>
                  {ROLE_LABELS[item]}
                </option>
              ))}
            </Select>
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Отмена
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              Сохранить
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
