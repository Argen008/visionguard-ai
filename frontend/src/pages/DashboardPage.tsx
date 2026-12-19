import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import { useAuth } from '../auth/AuthContext'
import { EventDetailModal } from '../components/EventDetailModal'
import { EventsTable } from '../components/EventsTable'
import type { EventItem } from '../api/types'
import { Badge, Card, EmptyState, ErrorBanner, Spinner } from '../components/ui'
import { startOfTodayIso } from '../lib/format'
import { CAMERA_STATUS_LABELS, HEALTH_BUCKET_LABELS, cameraHealthBucket } from '../lib/labels'
import { canAcknowledge } from '../lib/rbac'

export function DashboardPage() {
  const { user, selectedTenantId } = useAuth()
  const queryClient = useQueryClient()
  const tenantReady = user?.role !== 'superadmin' || Boolean(selectedTenantId)
  const [selected, setSelected] = useState<EventItem | null>(null)

  const healthQuery = useQuery({ queryKey: ['health'], queryFn: api.health })
  const camerasQuery = useQuery({
    queryKey: ['cameras', selectedTenantId],
    queryFn: () => api.listCameras({ page_size: 100 }),
    enabled: tenantReady,
  })
  const eventsTodayQuery = useQuery({
    queryKey: ['events-today', selectedTenantId],
    queryFn: () => api.listEvents({ from: startOfTodayIso(), page_size: 1 }),
    enabled: tenantReady,
  })
  const unackedQuery = useQuery({
    queryKey: ['events-new', selectedTenantId],
    queryFn: () => api.listEvents({ status: 'new', page_size: 1 }),
    enabled: tenantReady,
  })
  const recentQuery = useQuery({
    queryKey: ['events-recent', selectedTenantId],
    queryFn: () => api.listEvents({ page_size: 8 }),
    enabled: tenantReady,
  })

  const ackMutation = useMutation({
    mutationFn: (eventId: string) => api.acknowledgeEvent(eventId, { status: 'acknowledged' }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['events-recent'] })
      await queryClient.invalidateQueries({ queryKey: ['events-new'] })
    },
  })

  const cameras = camerasQuery.data?.items ?? []
  const enabledCameras = cameras.filter((camera) => camera.is_enabled).length
  const health = healthQuery.data

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-semibold text-white">Обзор</h2>
        <p className="text-sm text-slate-400">Сводка по камерам, событиям и состоянию API.</p>
      </div>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <Card>
          <p className="text-sm text-slate-400">Активные камеры</p>
          <p className="mt-2 text-3xl font-semibold text-white">{tenantReady ? enabledCameras : '—'}</p>
        </Card>
        <Card>
          <p className="text-sm text-slate-400">События сегодня</p>
          <p className="mt-2 text-3xl font-semibold text-white">{tenantReady ? (eventsTodayQuery.data?.total ?? 0) : '—'}</p>
        </Card>
        <Card>
          <p className="text-sm text-slate-400">Неподтверждённые</p>
          <p className="mt-2 text-3xl font-semibold text-white">{tenantReady ? (unackedQuery.data?.total ?? 0) : '—'}</p>
        </Card>
        <Card>
          <p className="text-sm text-slate-400">Состояние системы</p>
          <p className="mt-2 text-3xl font-semibold text-white">{health ? health.status : '—'}</p>
          <p className="mt-1 text-xs text-slate-400">
            {health ? `БД: ${health.db} · v${health.version}` : 'Нет ответа /health'}
          </p>
        </Card>
      </div>

      <Card>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-lg font-medium text-white">Состояние камер</h3>
          <Link to="/cameras" className="text-sm text-teal-300">
            Все камеры
          </Link>
        </div>
        {camerasQuery.isLoading ? <Spinner /> : null}
        {camerasQuery.error ? <ErrorBanner message={errorMessage(camerasQuery.error)} /> : null}
        {!camerasQuery.isLoading && cameras.length === 0 ? (
          <EmptyState title="Камеры не добавлены" description="Добавьте IP-камеру или канал регистратора, чтобы видеть состояние." />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {cameras.map((camera) => {
              const bucket = cameraHealthBucket(camera.status)
              const tone = bucket === 'online' ? 'ok' : bucket === 'offline' ? 'danger' : 'warn'
              return (
                <div key={camera.id} className="rounded-xl border border-slate-700 bg-slate-950/50 p-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-medium text-white">{camera.name}</p>
                      <p className="text-xs text-slate-400">{camera.location || camera.host}</p>
                    </div>
                    <Badge tone={tone}>{HEALTH_BUCKET_LABELS[bucket]}</Badge>
                  </div>
                  <p className="mt-2 text-xs text-slate-400">{CAMERA_STATUS_LABELS[camera.status]}</p>
                </div>
              )
            })}
          </div>
        )}
      </Card>

      <Card>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-lg font-medium text-white">Последние события</h3>
          <Link to="/events" className="text-sm text-teal-300">
            Вся лента
          </Link>
        </div>
        {recentQuery.isLoading ? <Spinner /> : null}
        {recentQuery.error ? <ErrorBanner message={errorMessage(recentQuery.error)} /> : null}
        {recentQuery.data ? (
          <EventsTable
            events={recentQuery.data.items}
            canAck={canAcknowledge(user?.role)}
            onOpen={setSelected}
            onAcknowledge={(event) => ackMutation.mutate(event.id)}
          />
        ) : null}
      </Card>
      <EventDetailModal
        event={selected}
        open={Boolean(selected)}
        canAck={canAcknowledge(user?.role)}
        onClose={() => setSelected(null)}
        onUpdated={(event) => {
          setSelected(event)
          void queryClient.invalidateQueries({ queryKey: ['events-recent'] })
        }}
      />
    </div>
  )
}
