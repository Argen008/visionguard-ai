import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import type { DetectionZone, RuleType } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { ZoneEditor } from '../components/ZoneEditor'
import { Button, Card, EmptyState, ErrorBanner, Field, Input, Select, Spinner } from '../components/ui'
import { RULE_TYPE_LABELS } from '../lib/labels'
import { canEditZones } from '../lib/rbac'

export function CameraZonesPage() {
  const { cameraId = '' } = useParams()
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const editable = canEditZones(user?.role)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [name, setName] = useState('Новая зона')
  const [ruleType, setRuleType] = useState<RuleType>('intrusion')
  const [points, setPoints] = useState<number[][]>([])
  const [enabled, setEnabled] = useState(true)
  const [backgroundUrl, setBackgroundUrl] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const cameraQuery = useQuery({ queryKey: ['camera', cameraId], queryFn: () => api.getCamera(cameraId), enabled: Boolean(cameraId) })
  const zonesQuery = useQuery({ queryKey: ['zones', cameraId], queryFn: () => api.listZones(cameraId), enabled: Boolean(cameraId) })
  const recentEventQuery = useQuery({
    queryKey: ['camera-recent-event', cameraId],
    queryFn: () => api.listEvents({ camera_id: cameraId, page_size: 1 }),
    enabled: Boolean(cameraId),
  })

  useEffect(() => {
    const snapshot = recentEventQuery.data?.items[0]?.media.find((item) => item.kind === 'snapshot')
    if (!snapshot) {
      setBackgroundUrl(null)
      return
    }
    void api.mediaSrc(snapshot.id).then(setBackgroundUrl).catch(() => setBackgroundUrl(null))
  }, [recentEventQuery.data])

  function loadZone(zone: DetectionZone) {
    setSelectedId(zone.id)
    setName(zone.name)
    setRuleType(zone.rule_type)
    setPoints(zone.polygon)
    setEnabled(zone.is_enabled)
  }

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (points.length < 2) throw new Error('Для зоны нужно минимум две точки')
      const payload = {
        name: name.trim(),
        polygon: points,
        rule_type: ruleType,
        is_enabled: enabled,
        params: { min_dwell_seconds: 2, cooldown_seconds: 60 },
      }
      if (selectedId) return api.updateZone(cameraId, selectedId, payload)
      return api.createZone(cameraId, payload)
    },
    onSuccess: async (zone) => {
      setFormError(null)
      setSelectedId(zone.id)
      await queryClient.invalidateQueries({ queryKey: ['zones', cameraId] })
    },
    onError: (err) => setFormError(errorMessage(err)),
  })

  const deleteMutation = useMutation({
    mutationFn: (zoneId: string) => api.deleteZone(cameraId, zoneId),
    onSuccess: async () => {
      setSelectedId(null)
      setPoints([])
      await queryClient.invalidateQueries({ queryKey: ['zones', cameraId] })
    },
  })

  const zones = zonesQuery.data?.items ?? []

  return (
    <div className="space-y-5">
      <div>
        <Link to="/cameras" className="text-sm text-teal-300">
          ← К списку камер
        </Link>
        <h2 className="mt-2 text-2xl font-semibold text-white">Зоны детекции</h2>
        <p className="text-sm text-slate-400">{cameraQuery.data ? cameraQuery.data.name : 'Камера'}</p>
      </div>
      <div className="grid gap-4 xl:grid-cols-[280px_1fr]">
        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-medium text-white">Зоны</h3>
            {editable ? (
              <Button
                variant="secondary"
                onClick={() => {
                  setSelectedId(null)
                  setName('Новая зона')
                  setRuleType('intrusion')
                  setPoints([])
                  setEnabled(true)
                }}
              >
                Новая
              </Button>
            ) : null}
          </div>
          {zonesQuery.isLoading ? <Spinner /> : null}
          {zones.length === 0 && !zonesQuery.isLoading ? <EmptyState title="Зоны не заданы" /> : null}
          <div className="space-y-2">
            {zones.map((zone) => (
              <button
                key={zone.id}
                type="button"
                className={`min-h-11 w-full rounded-lg border px-3 py-2 text-left text-sm ${selectedId === zone.id ? 'border-teal-400 bg-teal-500/10' : 'border-slate-700'}`}
                onClick={() => loadZone(zone)}
              >
                <p className="text-white">{zone.name}</p>
                <p className="text-xs text-slate-400">{RULE_TYPE_LABELS[zone.rule_type]}</p>
              </button>
            ))}
          </div>
        </Card>
        <Card className="space-y-3">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Название зоны">
              <Input value={name} onChange={(e) => setName(e.target.value)} disabled={!editable} />
            </Field>
            <Field label="Правило">
              <Select value={ruleType} onChange={(e) => setRuleType(e.target.value as RuleType)} disabled={!editable}>
                {Object.entries(RULE_TYPE_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <ZoneEditor points={points} onChange={setPoints} readOnly={!editable} backgroundUrl={backgroundUrl} />
          {!backgroundUrl ? (
            <p className="text-xs text-slate-400">Снимок камеры появится здесь после первого реального события с медиа.</p>
          ) : null}
          {editable ? (
            <div className="flex flex-wrap gap-2">
              <label className="flex items-center gap-2 text-sm text-slate-300">
                <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
                Зона активна
              </label>
              <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
                Сохранить зону
              </Button>
              {selectedId ? (
                <Button variant="danger" onClick={() => deleteMutation.mutate(selectedId)}>
                  Удалить
                </Button>
              ) : null}
            </div>
          ) : null}
        </Card>
      </div>
    </div>
  )
}
