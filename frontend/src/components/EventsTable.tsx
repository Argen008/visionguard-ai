import type { EventItem } from '../api/types'
import { formatDateTime } from '../lib/format'
import { EVENT_STATUS_LABELS, EVENT_TYPE_LABELS, SEVERITY_LABELS } from '../lib/labels'
import { Badge, Button, EmptyState } from './ui'

function severityTone(severity: EventItem['severity']) {
  if (severity === 'critical') return 'danger' as const
  if (severity === 'warning') return 'warn' as const
  return 'info' as const
}

function statusTone(status: EventItem['status']) {
  if (status === 'acknowledged') return 'ok' as const
  if (status === 'false_positive') return 'neutral' as const
  return 'warn' as const
}

export function EventsTable({
  events,
  canAck,
  onOpen,
  onAcknowledge,
}: {
  events: EventItem[]
  canAck: boolean
  onOpen: (event: EventItem) => void
  onAcknowledge?: (event: EventItem) => void
}) {
  if (!events.length) {
    return <EmptyState title="Событий нет" description="Когда система зафиксирует реальное событие, оно появится в этой ленте." />
  }

  return (
    <div>
      <div className="space-y-3 md:hidden">
        {events.map((event) => (
          <article key={event.id} className="rounded-xl border border-slate-700 bg-slate-950/40 p-3">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-medium text-white">{event.camera_name || event.camera_id}</p>
                <p className="text-xs text-slate-400">{formatDateTime(event.occurred_at)}</p>
              </div>
              <Badge tone={severityTone(event.severity)}>{SEVERITY_LABELS[event.severity]}</Badge>
            </div>
            <p className="mt-2 text-sm text-slate-200">{EVENT_TYPE_LABELS[event.event_type]}</p>
            <div className="mt-2">
              <Badge tone={statusTone(event.status)}>{EVENT_STATUS_LABELS[event.status]}</Badge>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button variant="secondary" onClick={() => onOpen(event)}>
                Открыть
              </Button>
              {canAck && event.status === 'new' && onAcknowledge ? (
                <Button onClick={() => onAcknowledge(event)}>Подтвердить</Button>
              ) : null}
            </div>
          </article>
        ))}
      </div>
      <div className="hidden overflow-x-auto md:block">
        <table className="min-w-full text-left text-sm">
          <thead className="text-slate-400">
            <tr>
              <th className="px-3 py-2 font-medium">Время</th>
              <th className="px-3 py-2 font-medium">Камера</th>
              <th className="px-3 py-2 font-medium">Тип</th>
              <th className="px-3 py-2 font-medium">Важность</th>
              <th className="px-3 py-2 font-medium">Статус</th>
              <th className="px-3 py-2 font-medium">Действия</th>
            </tr>
          </thead>
          <tbody>
            {events.map((event) => (
              <tr key={event.id} className="border-t border-slate-800">
                <td className="px-3 py-2 text-slate-200">{formatDateTime(event.occurred_at)}</td>
                <td className="px-3 py-2">{event.camera_name || event.camera_id}</td>
                <td className="px-3 py-2">{EVENT_TYPE_LABELS[event.event_type]}</td>
                <td className="px-3 py-2">
                  <Badge tone={severityTone(event.severity)}>{SEVERITY_LABELS[event.severity]}</Badge>
                </td>
                <td className="px-3 py-2">
                  <Badge tone={statusTone(event.status)}>{EVENT_STATUS_LABELS[event.status]}</Badge>
                </td>
                <td className="px-3 py-2">
                  <div className="flex flex-wrap gap-2">
                    <Button variant="secondary" onClick={() => onOpen(event)}>
                      Открыть
                    </Button>
                    {canAck && event.status === 'new' && onAcknowledge ? (
                      <Button onClick={() => onAcknowledge(event)}>Подтвердить</Button>
                    ) : null}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
