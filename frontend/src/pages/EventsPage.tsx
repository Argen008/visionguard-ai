import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import type { EventItem } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { EventDetailModal } from '../components/EventDetailModal'
import { EventsTable } from '../components/EventsTable'
import { Card, ErrorBanner, Field, Input, Pagination, Select, Spinner } from '../components/ui'
import { EVENT_STATUS_LABELS, EVENT_TYPE_LABELS } from '../lib/labels'
import { canAcknowledge } from '../lib/rbac'

export function EventsPage() {
  const { user, selectedTenantId } = useAuth()
  const queryClient = useQueryClient()
  const tenantReady = user?.role !== 'superadmin' || Boolean(selectedTenantId)
  const [page, setPage] = useState(1)
  const [cameraId, setCameraId] = useState('')
  const [eventType, setEventType] = useState('')
  const [status, setStatus] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [selected, setSelected] = useState<EventItem | null>(null)

  const camerasQuery = useQuery({
    queryKey: ['cameras', selectedTenantId],
    queryFn: () => api.listCameras({ page_size: 100 }),
    enabled: tenantReady,
  })
  const eventsQuery = useQuery({
    queryKey: ['events', selectedTenantId, page, cameraId, eventType, status, from, to],
    queryFn: () =>
      api.listEvents({
        page,
        page_size: 20,
        camera_id: cameraId || undefined,
        event_type: eventType || undefined,
        status: status || undefined,
        from: from ? new Date(from).toISOString() : undefined,
        to: to ? new Date(to).toISOString() : undefined,
      }),
    enabled: tenantReady,
  })

  const ackMutation = useMutation({
    mutationFn: (eventId: string) => api.acknowledgeEvent(eventId, { status: 'acknowledged' }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['events'] })
    },
  })

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-semibold text-white">События и медиа</h2>
        <p className="text-sm text-slate-400">Фильтрация по камере, типу, периоду и статусу подтверждения.</p>
      </div>
      <Card>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
          <Field label="Камера">
            <Select value={cameraId} onChange={(e) => { setCameraId(e.target.value); setPage(1) }}>
              <option value="">Все камеры</option>
              {(camerasQuery.data?.items ?? []).map((camera) => (
                <option key={camera.id} value={camera.id}>
                  {camera.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Тип события">
            <Select value={eventType} onChange={(e) => { setEventType(e.target.value); setPage(1) }}>
              <option value="">Все типы</option>
              {Object.entries(EVENT_TYPE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Статус">
            <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="">Все статусы</option>
              {Object.entries(EVENT_STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="С">
            <Input type="datetime-local" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1) }} />
          </Field>
          <Field label="По">
            <Input type="datetime-local" value={to} onChange={(e) => { setTo(e.target.value); setPage(1) }} />
          </Field>
        </div>
      </Card>
      <Card>
        {eventsQuery.isLoading ? <Spinner /> : null}
        {eventsQuery.error ? <ErrorBanner message={errorMessage(eventsQuery.error)} /> : null}
        {eventsQuery.data ? (
          <>
            <EventsTable
              events={eventsQuery.data.items}
              canAck={canAcknowledge(user?.role)}
              onOpen={setSelected}
              onAcknowledge={(event) => ackMutation.mutate(event.id)}
            />
            <Pagination
              page={eventsQuery.data.page}
              pageSize={eventsQuery.data.page_size}
              total={eventsQuery.data.total}
              onPage={setPage}
            />
          </>
        ) : null}
      </Card>
      <EventDetailModal
        event={selected}
        open={Boolean(selected)}
        canAck={canAcknowledge(user?.role)}
        onClose={() => setSelected(null)}
        onUpdated={(event) => {
          setSelected(event)
          void queryClient.invalidateQueries({ queryKey: ['events'] })
        }}
      />
    </div>
  )
}
