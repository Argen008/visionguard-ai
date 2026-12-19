import { useEffect, useState } from 'react'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import type { EventItem } from '../api/types'
import { formatDateTime } from '../lib/format'
import { EVENT_STATUS_LABELS, EVENT_TYPE_LABELS, SEVERITY_LABELS } from '../lib/labels'
import { Button, ErrorBanner, Modal, Textarea } from './ui'

export function EventDetailModal({
  event,
  open,
  canAck,
  onClose,
  onUpdated,
}: {
  event: EventItem | null
  open: boolean
  canAck: boolean
  onClose: () => void
  onUpdated: (event: EventItem) => void
}) {
  const [snapshotUrl, setSnapshotUrl] = useState<string | null>(null)
  const [clipUrl, setClipUrl] = useState<string | null>(null)
  const [comment, setComment] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function loadMedia() {
      setSnapshotUrl(null)
      setClipUrl(null)
      setError(null)
      if (!event) return
      const snapshot = event.media.find((item) => item.kind === 'snapshot')
      const clip = event.media.find((item) => item.kind === 'clip')
      try {
        if (snapshot) {
          const url = await api.mediaSrc(snapshot.id)
          if (!cancelled) setSnapshotUrl(url)
        }
        if (clip) {
          const url = await api.mediaSrc(clip.id)
          if (!cancelled) setClipUrl(url)
        }
      } catch (err) {
        if (!cancelled) setError(errorMessage(err, 'Не удалось загрузить медиа'))
      }
    }
    void loadMedia()
    return () => {
      cancelled = true
    }
  }, [event])

  async function acknowledge(status: 'acknowledged' | 'false_positive') {
    if (!event) return
    setBusy(true)
    setError(null)
    try {
      const updated = await api.acknowledgeEvent(event.id, { status, comment: comment || null })
      onUpdated(updated)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title="Карточка события" open={open} onClose={onClose} wide>
      {!event ? null : (
        <div className="space-y-4">
          {error ? <ErrorBanner message={error} /> : null}
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-slate-700 bg-slate-950 p-2">
              {snapshotUrl ? (
                <img src={snapshotUrl} alt="Снимок события" className="max-h-[70dvh] w-full object-contain md:max-h-72" />
              ) : (
                <p className="py-16 text-center text-sm text-slate-400">Снимок недоступен</p>
              )}
            </div>
            <div className="rounded-xl border border-slate-700 bg-slate-950 p-2">
              {clipUrl ? (
                <video src={clipUrl} controls playsInline className="max-h-[70dvh] w-full md:max-h-72" />
              ) : (
                <p className="py-16 text-center text-sm text-slate-400">Видеоклип недоступен</p>
              )}
            </div>
          </div>
          <dl className="grid gap-2 text-sm md:grid-cols-2">
            <div>
              <dt className="text-slate-400">Камера</dt>
              <dd>{event.camera_name || event.camera_id}</dd>
            </div>
            <div>
              <dt className="text-slate-400">Зона</dt>
              <dd>{event.zone_name || '—'}</dd>
            </div>
            <div>
              <dt className="text-slate-400">Тип</dt>
              <dd>{EVENT_TYPE_LABELS[event.event_type]}</dd>
            </div>
            <div>
              <dt className="text-slate-400">Важность</dt>
              <dd>{SEVERITY_LABELS[event.severity]}</dd>
            </div>
            <div>
              <dt className="text-slate-400">Статус</dt>
              <dd>{EVENT_STATUS_LABELS[event.status]}</dd>
            </div>
            <div>
              <dt className="text-slate-400">Время</dt>
              <dd>{formatDateTime(event.occurred_at)}</dd>
            </div>
            <div>
              <dt className="text-slate-400">Людей</dt>
              <dd>{event.person_count ?? '—'}</dd>
            </div>
            <div>
              <dt className="text-slate-400">Уверенность</dt>
              <dd>{event.confidence == null ? '—' : event.confidence.toFixed(2)}</dd>
            </div>
          </dl>
          <pre className="max-w-full overflow-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-300">
            {JSON.stringify(event.metadata, null, 2)}
          </pre>
          {canAck && event.status === 'new' ? (
            <div className="space-y-2">
              <Textarea
                rows={2}
                placeholder="Комментарий оператора"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
              <div className="flex flex-wrap gap-2">
                <Button disabled={busy} onClick={() => void acknowledge('acknowledged')}>
                  Подтвердить
                </Button>
                <Button variant="secondary" disabled={busy} onClick={() => void acknowledge('false_positive')}>
                  Ложное срабатывание
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      )}
    </Modal>
  )
}
