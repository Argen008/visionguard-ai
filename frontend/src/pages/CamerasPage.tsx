import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import type { Camera, DiscoverOnvifResponse, TestConnectionResponse } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { CameraForm, toCreatePayload, toUpdatePayload, type CameraFormValues } from '../components/CameraForm'
import { Badge, Button, Card, EmptyState, ErrorBanner, Field, Input, Modal, Spinner } from '../components/ui'
import { CAMERA_STATUS_LABELS, DEVICE_LABELS, VENDOR_LABELS, cameraHealthBucket, HEALTH_BUCKET_LABELS } from '../lib/labels'
import { canManageCameras, canTestCameras } from '../lib/rbac'

export function CamerasPage() {
  const { user, selectedTenantId } = useAuth()
  const queryClient = useQueryClient()
  const tenantReady = user?.role !== 'superadmin' || Boolean(selectedTenantId)
  const [editing, setEditing] = useState<Camera | null | undefined>(undefined)
  const [discoverOpen, setDiscoverOpen] = useState(false)
  const [cidr, setCidr] = useState('')
  const [discoverResult, setDiscoverResult] = useState<DiscoverOnvifResponse | null>(null)
  const [testResult, setTestResult] = useState<TestConnectionResponse | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const camerasQuery = useQuery({
    queryKey: ['cameras', selectedTenantId],
    queryFn: () => api.listCameras({ page_size: 100 }),
    enabled: tenantReady,
  })

  const saveMutation = useMutation({
    mutationFn: async (values: CameraFormValues) => {
      if (editing) return api.updateCamera(editing.id, toUpdatePayload(values))
      return api.createCamera(toCreatePayload(values))
    },
    onSuccess: async () => {
      setEditing(undefined)
      setFormError(null)
      await queryClient.invalidateQueries({ queryKey: ['cameras'] })
    },
    onError: (err) => setFormError(errorMessage(err)),
  })

  const testMutation = useMutation({
    mutationFn: (cameraId: string) => api.testConnection(cameraId),
    onSuccess: async (result) => {
      setTestResult(result)
      await queryClient.invalidateQueries({ queryKey: ['cameras'] })
    },
  })

  const discoverMutation = useMutation({
    mutationFn: () => api.discoverOnvif({ timeout_seconds: 5, network_cidr: cidr || null }),
    onSuccess: setDiscoverResult,
  })

  const deleteMutation = useMutation({
    mutationFn: (cameraId: string) => api.deleteCamera(cameraId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['cameras'] })
    },
  })

  const cameras = camerasQuery.data?.items ?? []

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold text-white">Камеры и DVR/NVR</h2>
          <p className="text-sm text-slate-400">Подключение к уже установленным Hikvision, Dahua, ONVIF и RTSP-устройствам.</p>
        </div>
        <div className="flex gap-2">
          {canTestCameras(user?.role) ? (
            <Button variant="secondary" onClick={() => setDiscoverOpen(true)}>
              ONVIF discovery
            </Button>
          ) : null}
          {canManageCameras(user?.role) ? <Button onClick={() => setEditing(null)}>Добавить камеру</Button> : null}
        </div>
      </div>

      {testResult ? (
        <Card>
          <p className="text-sm text-slate-200">
            Проверка {testResult.success ? 'успешна' : 'не удалась'}: {CAMERA_STATUS_LABELS[testResult.status]}
            {testResult.latency_ms != null ? ` · ${testResult.latency_ms} мс` : ''}
            {testResult.error_code ? ` · ${testResult.error_code}` : ''}
          </p>
        </Card>
      ) : null}

      <Card>
        {camerasQuery.isLoading ? <Spinner /> : null}
        {camerasQuery.error ? <ErrorBanner message={errorMessage(camerasQuery.error)} /> : null}
        {!camerasQuery.isLoading && cameras.length === 0 ? (
          <EmptyState title="Камеры не добавлены" description="Список пуст, пока администратор не добавит устройство." />
        ) : (
          <>
            <div className="space-y-3 md:hidden">
              {cameras.map((camera) => {
                const bucket = cameraHealthBucket(camera.status)
                return (
                  <article key={camera.id} className="rounded-xl border border-slate-700 bg-slate-950/40 p-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate font-medium text-white">{camera.name}</p>
                        <p className="text-xs text-slate-400">
                          {DEVICE_LABELS[camera.device_type]} · {VENDOR_LABELS[camera.vendor]}
                        </p>
                        <p className="text-xs text-slate-400">
                          {camera.host}:{camera.rtsp_port}
                        </p>
                      </div>
                      <Badge tone={bucket === 'online' ? 'ok' : bucket === 'offline' ? 'danger' : 'warn'}>
                        {HEALTH_BUCKET_LABELS[bucket]}
                      </Badge>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <Link to={`/cameras/${camera.id}/zones`} className="inline-flex min-h-11 items-center rounded-lg bg-slate-800 px-3 py-2 text-sm">
                        Зоны
                      </Link>
                      {canTestCameras(user?.role) ? (
                        <Button variant="secondary" onClick={() => testMutation.mutate(camera.id)}>
                          Проверить соединение
                        </Button>
                      ) : null}
                      {canManageCameras(user?.role) ? (
                        <>
                          <Button variant="secondary" onClick={() => setEditing(camera)}>
                            Изменить
                          </Button>
                          <Button variant="danger" onClick={() => deleteMutation.mutate(camera.id)}>
                            Удалить
                          </Button>
                        </>
                      ) : null}
                    </div>
                  </article>
                )
              })}
            </div>
            <div className="hidden overflow-x-auto md:block">
              <table className="min-w-full text-left text-sm">
                <thead className="text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Название</th>
                    <th className="px-3 py-2">Вендор</th>
                    <th className="px-3 py-2">Адрес</th>
                    <th className="px-3 py-2">Статус</th>
                    <th className="px-3 py-2">Действия</th>
                  </tr>
                </thead>
                <tbody>
                  {cameras.map((camera) => {
                    const bucket = cameraHealthBucket(camera.status)
                    return (
                      <tr key={camera.id} className="border-t border-slate-800">
                        <td className="px-3 py-2">
                          <p className="text-white">{camera.name}</p>
                          <p className="text-xs text-slate-400">{DEVICE_LABELS[camera.device_type]}</p>
                        </td>
                        <td className="px-3 py-2">{VENDOR_LABELS[camera.vendor]}</td>
                        <td className="px-3 py-2">
                          {camera.host}:{camera.rtsp_port}
                        </td>
                        <td className="px-3 py-2">
                          <Badge tone={bucket === 'online' ? 'ok' : bucket === 'offline' ? 'danger' : 'warn'}>
                            {HEALTH_BUCKET_LABELS[bucket]}
                          </Badge>
                        </td>
                        <td className="px-3 py-2">
                          <div className="flex flex-wrap gap-2">
                            <Link to={`/cameras/${camera.id}/zones`} className="inline-flex min-h-11 items-center rounded-lg bg-slate-800 px-3 py-2 text-sm">
                              Зоны
                            </Link>
                            {canTestCameras(user?.role) ? (
                              <Button variant="secondary" onClick={() => testMutation.mutate(camera.id)}>
                                Проверить соединение
                              </Button>
                            ) : null}
                            {canManageCameras(user?.role) ? (
                              <>
                                <Button variant="secondary" onClick={() => setEditing(camera)}>
                                  Изменить
                                </Button>
                                <Button variant="danger" onClick={() => deleteMutation.mutate(camera.id)}>
                                  Удалить
                                </Button>
                              </>
                            ) : null}
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>

      <Modal
        title={editing ? 'Редактирование камеры' : 'Новая камера'}
        open={editing !== undefined}
        onClose={() => setEditing(undefined)}
        wide
      >
        {formError ? <ErrorBanner message={formError} /> : null}
        <CameraForm
          camera={editing}
          submitting={saveMutation.isPending}
          onCancel={() => setEditing(undefined)}
          onSubmit={async (values) => {
            await saveMutation.mutateAsync(values)
          }}
        />
      </Modal>

      <Modal title="ONVIF discovery" open={discoverOpen} onClose={() => setDiscoverOpen(false)}>
        <div className="space-y-3">
          <Field label="Сеть CIDR (необязательно)">
            <Input value={cidr} onChange={(e) => setCidr(e.target.value)} placeholder="192.168.1.0/24" />
          </Field>
          <Button onClick={() => discoverMutation.mutate()} disabled={discoverMutation.isPending}>
            Запустить поиск
          </Button>
          {discoverMutation.error ? <ErrorBanner message={errorMessage(discoverMutation.error)} /> : null}
          {discoverResult && discoverResult.devices.length === 0 ? (
            <EmptyState title="Устройства не найдены" description="Поиск вернул пустой список. Это реальное состояние сети, а не ошибка интерфейса." />
          ) : null}
          {discoverResult?.devices.map((device) => (
            <div key={`${device.host}-${device.onvif_port}`} className="rounded-lg border border-slate-700 p-3 text-sm">
              <p className="text-white">
                {device.host}:{device.onvif_port}
              </p>
              <p className="text-slate-400">
                {device.manufacturer || 'Производитель неизвестен'} {device.model || ''}
              </p>
            </div>
          ))}
        </div>
      </Modal>
    </div>
  )
}
