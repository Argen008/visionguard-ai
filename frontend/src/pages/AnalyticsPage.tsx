import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import { useAuth } from '../auth/AuthContext'
import { Button, Card, EmptyState, ErrorBanner, Field, Input, Spinner } from '../components/ui'
import { downloadBlob, formatDate, isoDaysAgo, mondayOfWeek, todayDateInput } from '../lib/format'
import { EVENT_TYPE_LABELS } from '../lib/labels'

export function AnalyticsPage() {
  const { user, selectedTenantId } = useAuth()
  const tenantReady = user?.role !== 'superadmin' || Boolean(selectedTenantId)
  const [dailyDate, setDailyDate] = useState(todayDateInput())
  const [weekStart, setWeekStart] = useState(mondayOfWeek())

  const summaryQuery = useQuery({
    queryKey: ['analytics', selectedTenantId],
    queryFn: () => api.analyticsSummary({ from: isoDaysAgo(7), to: new Date().toISOString() }),
    enabled: tenantReady,
  })
  const dailyQuery = useQuery({
    queryKey: ['report-daily', selectedTenantId, dailyDate],
    queryFn: () => api.dailyReport(dailyDate),
    enabled: tenantReady,
  })
  const weeklyQuery = useQuery({
    queryKey: ['report-weekly', selectedTenantId, weekStart],
    queryFn: () => api.weeklyReport(weekStart),
    enabled: tenantReady,
  })

  const exportMutation = useMutation({
    mutationFn: async ({ reportId, format }: { reportId: string; format: 'pdf' | 'csv' }) => {
      const blob = await api.exportReport(reportId, format)
      downloadBlob(blob, `visionguard-report.${format}`)
    },
  })

  const summary = summaryQuery.data
  const daySeries = summary?.by_day ?? []
  const hourSeries = summary?.by_hour ?? []
  const typeSeries = Object.entries(summary?.by_type ?? {}).map(([type, events]) => ({
    type: EVENT_TYPE_LABELS[type as keyof typeof EVENT_TYPE_LABELS] || type,
    events,
  }))

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-semibold text-white">Аналитика и отчёты</h2>
        <p className="text-sm text-slate-400">Графики и отчёты строятся только из событий в базе.</p>
      </div>
      {summaryQuery.isLoading ? <Spinner /> : null}
      {summaryQuery.error ? <ErrorBanner message={errorMessage(summaryQuery.error)} /> : null}
      {summary ? (
        <>
          <div className="grid gap-3 md:grid-cols-3">
            <Card>
              <p className="text-sm text-slate-400">Событий за 7 дней</p>
              <p className="mt-2 text-3xl font-semibold">{summary.total_events}</p>
            </Card>
            <Card>
              <p className="text-sm text-slate-400">Подтверждено</p>
              <p className="mt-2 text-3xl font-semibold">{summary.acknowledged}</p>
            </Card>
            <Card>
              <p className="text-sm text-slate-400">Ложные</p>
              <p className="mt-2 text-3xl font-semibold">{summary.false_positive}</p>
            </Card>
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <h3 className="mb-3 font-medium text-white">По дням</h3>
              {daySeries.length === 0 ? (
                <EmptyState title="Нет данных" description="За выбранный период событий не зафиксировано." />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={daySeries}>
                      <CartesianGrid stroke="#1e3a54" />
                      <XAxis dataKey="date" stroke="#94a3b8" />
                      <YAxis allowDecimals={false} stroke="#94a3b8" />
                      <Tooltip />
                      <Line type="monotone" dataKey="events" stroke="#2dd4bf" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
            <Card>
              <h3 className="mb-3 font-medium text-white">По часам</h3>
              {hourSeries.length === 0 ? (
                <EmptyState title="Нет данных" />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={hourSeries}>
                      <CartesianGrid stroke="#1e3a54" />
                      <XAxis dataKey="hour" stroke="#94a3b8" />
                      <YAxis allowDecimals={false} stroke="#94a3b8" />
                      <Tooltip />
                      <Bar dataKey="events" fill="#38bdf8" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          </div>
          <Card>
            <h3 className="mb-3 font-medium text-white">По типам</h3>
            {typeSeries.length === 0 ? (
              <EmptyState title="Нет данных" />
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={typeSeries}>
                    <CartesianGrid stroke="#1e3a54" />
                      <XAxis dataKey="type" stroke="#94a3b8" interval={0} angle={-20} textAnchor="end" height={60} />
                    <YAxis allowDecimals={false} stroke="#94a3b8" />
                    <Tooltip />
                    <Bar dataKey="events" fill="#2dd4bf" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>
        </>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-2">
        <Card className="space-y-3">
          <h3 className="font-medium text-white">Ежедневный отчёт</h3>
          <Field label="Дата">
            <Input type="date" lang="ru-RU" value={dailyDate} onChange={(e) => setDailyDate(e.target.value)} />
            <p className="text-xs text-slate-400">{formatDate(`${dailyDate}T00:00:00Z`)}</p>
          </Field>
          {dailyQuery.error ? <ErrorBanner message={errorMessage(dailyQuery.error)} /> : null}
          {dailyQuery.data ? (
            <>
              <p className="text-sm text-slate-300">
                Событий: {dailyQuery.data.data.total_events ?? 0}
                {(dailyQuery.data.data.total_events ?? 0) === 0 ? ' — Событий не зафиксировано' : ''}
              </p>
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => exportMutation.mutate({ reportId: dailyQuery.data.id, format: 'csv' })}>
                  Экспорт CSV
                </Button>
                <Button variant="secondary" onClick={() => exportMutation.mutate({ reportId: dailyQuery.data.id, format: 'pdf' })}>
                  Экспорт PDF
                </Button>
              </div>
            </>
          ) : null}
        </Card>
        <Card className="space-y-3">
          <h3 className="font-medium text-white">Недельный отчёт</h3>
          <Field label="Начало недели">
            <Input type="date" lang="ru-RU" value={weekStart} onChange={(e) => setWeekStart(e.target.value)} />
            <p className="text-xs text-slate-400">{formatDate(`${weekStart}T00:00:00Z`)}</p>
          </Field>
          {weeklyQuery.error ? <ErrorBanner message={errorMessage(weeklyQuery.error)} /> : null}
          {weeklyQuery.data ? (
            <>
              <p className="text-sm text-slate-300">
                Событий: {weeklyQuery.data.data.total_events ?? 0}
                {(weeklyQuery.data.data.total_events ?? 0) === 0 ? ' — Событий не зафиксировано' : ''}
              </p>
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => exportMutation.mutate({ reportId: weeklyQuery.data.id, format: 'csv' })}>
                  Экспорт CSV
                </Button>
                <Button variant="secondary" onClick={() => exportMutation.mutate({ reportId: weeklyQuery.data.id, format: 'pdf' })}>
                  Экспорт PDF
                </Button>
              </div>
            </>
          ) : null}
        </Card>
      </div>
    </div>
  )
}
