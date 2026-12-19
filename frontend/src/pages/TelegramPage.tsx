import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api } from '../api/endpoints'
import { errorMessage } from '../api/errors'
import { Button, Card, EmptyState, ErrorBanner, Field, Input, Select, Spinner } from '../components/ui'

export function TelegramPage() {
  const queryClient = useQueryClient()
  const settingsQuery = useQuery({ queryKey: ['telegram-settings'], queryFn: api.telegramSettings })
  const [enabled, setEnabled] = useState(false)
  const [language, setLanguage] = useState('ru')
  const [dailyTime, setDailyTime] = useState('09:00')
  const [weeklyDay, setWeeklyDay] = useState(1)
  const [weeklyTime, setWeeklyTime] = useState('09:30')
  const [sendSnapshot, setSendSnapshot] = useState(true)
  const [sendClip, setSendClip] = useState(true)
  const [linkCode, setLinkCode] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    const data = settingsQuery.data
    if (!data) return
    setEnabled(data.is_enabled)
    setLanguage(data.language)
    setDailyTime(data.daily_report_time)
    setWeeklyDay(data.weekly_report_day)
    setWeeklyTime(data.weekly_report_time)
    setSendSnapshot(data.send_snapshot)
    setSendClip(data.send_clip)
  }, [settingsQuery.data])

  const saveMutation = useMutation({
    mutationFn: () =>
      api.updateTelegramSettings({
        is_enabled: enabled,
        language,
        daily_report_time: dailyTime,
        weekly_report_day: weeklyDay,
        weekly_report_time: weeklyTime,
        send_snapshot: sendSnapshot,
        send_clip: sendClip,
      }),
    onSuccess: async () => {
      setNotice('Настройки сохранены')
      await queryClient.invalidateQueries({ queryKey: ['telegram-settings'] })
    },
  })

  const linkMutation = useMutation({
    mutationFn: api.createTelegramLinkCode,
    onSuccess: (data) => setLinkCode(`${data.code} · действует до ${data.expires_at}`),
  })

  const testMutation = useMutation({
    mutationFn: (subscriptionId: string) => api.testTelegramNotification(subscriptionId),
    onSuccess: (data) => {
      setNotice(data.success ? 'Тестовое уведомление отправлено' : data.error || 'Тестовое уведомление не отправлено')
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.deleteTelegramSubscription(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['telegram-settings'] })
    },
  })

  const settings = settingsQuery.data

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-2xl font-semibold text-white">Telegram</h2>
        <p className="text-sm text-slate-400">Уведомления и отчёты уходят только в привязанные чаты компании.</p>
      </div>
      {settingsQuery.isLoading ? <Spinner /> : null}
      {settingsQuery.error ? <ErrorBanner message={errorMessage(settingsQuery.error)} /> : null}
      {notice ? <Card>{notice}</Card> : null}
      {settings ? (
        <>
          <Card className="space-y-3">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
              Бот включён
            </label>
            <div className="grid gap-3 md:grid-cols-2">
              <Field label="Язык">
                <Select value={language} onChange={(e) => setLanguage(e.target.value)}>
                  <option value="ru">Русский</option>
                  <option value="en">English</option>
                </Select>
              </Field>
              <Field label="Имя бота">
                <Input value={settings.bot_username || 'не задано'} disabled />
              </Field>
              <Field label="Время ежедневного отчёта">
                <Input type="time" value={dailyTime} onChange={(e) => setDailyTime(e.target.value)} />
              </Field>
              <Field label="День недельного отчёта (1=пн)">
                <Input type="number" min={1} max={7} value={weeklyDay} onChange={(e) => setWeeklyDay(Number(e.target.value))} />
              </Field>
              <Field label="Время недельного отчёта">
                <Input type="time" value={weeklyTime} onChange={(e) => setWeeklyTime(e.target.value)} />
              </Field>
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={sendSnapshot} onChange={(e) => setSendSnapshot(e.target.checked)} />
              Отправлять снимок
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={sendClip} onChange={(e) => setSendClip(e.target.checked)} />
              Отправлять клип
            </label>
            <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
              Сохранить настройки
            </Button>
            {saveMutation.error ? <ErrorBanner message={errorMessage(saveMutation.error)} /> : null}
          </Card>
          <Card className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-medium text-white">Подписки чатов</h3>
              <Button variant="secondary" onClick={() => linkMutation.mutate()}>
                Получить код привязки
              </Button>
            </div>
            {linkCode ? <p className="text-sm text-teal-200">Отправьте боту: /start {linkCode}</p> : null}
            {settings.subscriptions.length === 0 ? (
              <EmptyState title="Чаты не привязаны" description="Создайте код и отправьте его боту командой /start." />
            ) : (
              settings.subscriptions.map((sub) => (
                <div key={sub.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-700 p-3">
                  <div>
                    <p className="text-white">{sub.chat_title || sub.chat_id}</p>
                    <p className="text-xs text-slate-400">chat_id: {sub.chat_id}</p>
                  </div>
                  <div className="flex gap-2">
                    <Button variant="secondary" onClick={() => testMutation.mutate(sub.id)}>
                      Тестовое уведомление
                    </Button>
                    <Button variant="danger" onClick={() => deleteMutation.mutate(sub.id)}>
                      Отвязать
                    </Button>
                  </div>
                </div>
              ))
            )}
          </Card>
        </>
      ) : null}
    </div>
  )
}
