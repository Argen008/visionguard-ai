import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import { Card, EmptyState, ErrorBanner, Field, Input, Pagination, Spinner } from '../components/ui'
import { formatDateTime } from '../lib/format'

export function AuditPage() {
  const [page, setPage] = useState(1)
  const [action, setAction] = useState('')
  const logsQuery = useQuery({
    queryKey: ['audit-logs', page, action],
    queryFn: () => api.listAuditLogs({ page, page_size: 20, action: action || undefined }),
  })
  const items = logsQuery.data?.items ?? []

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-semibold text-white">Журнал аудита</h2>
        <p className="text-sm text-slate-400">Доступен администратору компании и суперадмину.</p>
      </div>
      <Card>
        <Field label="Действие">
          <Input value={action} onChange={(e) => { setAction(e.target.value); setPage(1) }} placeholder="camera.create" />
        </Field>
      </Card>
      <Card>
        {logsQuery.isLoading ? <Spinner /> : null}
        {logsQuery.error ? <ErrorBanner message={errorMessage(logsQuery.error)} /> : null}
        {items.length === 0 && !logsQuery.isLoading ? <EmptyState title="Записей аудита нет" /> : null}
        {items.length > 0 ? (
          <>
            <div className="space-y-3 md:hidden">
              {items.map((item) => (
                <article key={item.id} className="rounded-xl border border-slate-700 bg-slate-950/40 p-3 text-sm">
                  <p className="font-medium text-white">{item.action}</p>
                  <p className="text-xs text-slate-400">{formatDateTime(item.created_at)}</p>
                  <p className="mt-2 break-all text-slate-300">
                    {item.resource_type || '—'} {item.resource_id || ''}
                  </p>
                  <p className="text-xs text-slate-400">{item.ip_address || '—'}</p>
                </article>
              ))}
            </div>
            <div className="hidden overflow-x-auto md:block">
              <table className="min-w-full text-left text-sm">
                <thead className="text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Время</th>
                    <th className="px-3 py-2">Действие</th>
                    <th className="px-3 py-2">Ресурс</th>
                    <th className="px-3 py-2">IP</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr key={item.id} className="border-t border-slate-800">
                      <td className="px-3 py-2">{formatDateTime(item.created_at)}</td>
                      <td className="px-3 py-2">{item.action}</td>
                      <td className="px-3 py-2">
                        {item.resource_type || '—'} {item.resource_id || ''}
                      </td>
                      <td className="px-3 py-2">{item.ip_address || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
        {logsQuery.data ? (
          <Pagination
            page={logsQuery.data.page}
            pageSize={logsQuery.data.page_size}
            total={logsQuery.data.total}
            onPage={setPage}
          />
        ) : null}
      </Card>
    </div>
  )
}
