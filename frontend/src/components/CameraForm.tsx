import { useMemo, useState, type FormEvent } from 'react'
import type { Camera, CameraCreate, CameraUpdate, CameraVendor, DeviceType, StreamProfile } from '../api/types'
import { DEVICE_LABELS, STREAM_LABELS, VENDOR_LABELS } from '../lib/labels'
import { Button, Field, Input, Select } from './ui'

export interface CameraFormValues {
  name: string
  location: string
  vendor: CameraVendor
  device_type: DeviceType
  host: string
  rtsp_port: number
  onvif_port: number
  channel: string
  stream_profile: StreamProfile
  rtsp_path: string
  username: string
  password: string
  analysis_fps: number
  is_enabled: boolean
}

const PRESETS: Record<CameraVendor, Partial<CameraFormValues>> = {
  hikvision: {
    vendor: 'hikvision',
    device_type: 'nvr',
    rtsp_port: 554,
    onvif_port: 80,
    channel: '1',
    stream_profile: 'sub',
    rtsp_path: '',
  },
  dahua: {
    vendor: 'dahua',
    device_type: 'nvr',
    rtsp_port: 554,
    onvif_port: 80,
    channel: '1',
    stream_profile: 'sub',
    rtsp_path: '',
  },
  onvif: {
    vendor: 'onvif',
    device_type: 'ip_camera',
    rtsp_port: 554,
    onvif_port: 80,
    channel: '',
    stream_profile: 'sub',
    rtsp_path: '',
  },
  generic_rtsp: {
    vendor: 'generic_rtsp',
    device_type: 'ip_camera',
    rtsp_port: 554,
    onvif_port: 80,
    channel: '',
    stream_profile: 'sub',
    rtsp_path: '/stream1',
  },
}

export function defaultCameraValues(camera?: Camera | null): CameraFormValues {
  if (!camera) {
    return {
      name: '',
      location: '',
      vendor: 'hikvision',
      device_type: 'nvr',
      host: '',
      rtsp_port: 554,
      onvif_port: 80,
      channel: '1',
      stream_profile: 'sub',
      rtsp_path: '',
      username: '',
      password: '',
      analysis_fps: 3,
      is_enabled: true,
    }
  }
  return {
    name: camera.name,
    location: camera.location,
    vendor: camera.vendor,
    device_type: camera.device_type,
    host: camera.host,
    rtsp_port: camera.rtsp_port,
    onvif_port: camera.onvif_port,
    channel: camera.channel == null ? '' : String(camera.channel),
    stream_profile: camera.stream_profile,
    rtsp_path: camera.rtsp_path ?? '',
    username: camera.username,
    password: '',
    analysis_fps: camera.analysis_fps,
    is_enabled: camera.is_enabled,
  }
}

export function applyVendorPreset(values: CameraFormValues, vendor: CameraVendor): CameraFormValues {
  return { ...values, ...PRESETS[vendor], vendor }
}

export function validateCameraForm(values: CameraFormValues, isEdit: boolean): string | null {
  if (!values.name.trim()) return 'Укажите название камеры'
  if (!values.host.trim()) return 'Укажите адрес устройства'
  if (!values.username.trim()) return 'Укажите имя пользователя камеры'
  if (!isEdit && !values.password) return 'Укажите пароль камеры'
  if (values.analysis_fps < 2 || values.analysis_fps > 5) return 'Частота анализа должна быть от 2 до 5 FPS'
  if (values.vendor === 'generic_rtsp' && !values.rtsp_path.trim()) return 'Для Generic RTSP укажите путь потока'
  return null
}

export function toCreatePayload(values: CameraFormValues): CameraCreate {
  return {
    name: values.name.trim(),
    location: values.location.trim(),
    vendor: values.vendor,
    device_type: values.device_type,
    host: values.host.trim(),
    rtsp_port: Number(values.rtsp_port),
    onvif_port: Number(values.onvif_port),
    channel: values.channel ? Number(values.channel) : null,
    stream_profile: values.stream_profile,
    rtsp_path: values.rtsp_path.trim() || null,
    username: values.username.trim(),
    password: values.password,
    analysis_fps: Number(values.analysis_fps),
  }
}

export function toUpdatePayload(values: CameraFormValues): CameraUpdate {
  const payload: CameraUpdate = {
    name: values.name.trim(),
    location: values.location.trim(),
    vendor: values.vendor,
    device_type: values.device_type,
    host: values.host.trim(),
    rtsp_port: Number(values.rtsp_port),
    onvif_port: Number(values.onvif_port),
    channel: values.channel ? Number(values.channel) : null,
    stream_profile: values.stream_profile,
    rtsp_path: values.rtsp_path.trim() || null,
    username: values.username.trim(),
    analysis_fps: Number(values.analysis_fps),
    is_enabled: values.is_enabled,
  }
  if (values.password) payload.password = values.password
  return payload
}

export function CameraForm({
  camera,
  submitting,
  onSubmit,
  onCancel,
}: {
  camera?: Camera | null
  submitting?: boolean
  onSubmit: (values: CameraFormValues) => Promise<void> | void
  onCancel: () => void
}) {
  const isEdit = Boolean(camera)
  const [values, setValues] = useState<CameraFormValues>(() => defaultCameraValues(camera))
  const [error, setError] = useState<string | null>(null)
  const pathHint = useMemo(() => {
    if (values.vendor === 'hikvision') {
      const channel = values.channel || '1'
      const suffix = values.stream_profile === 'main' ? '01' : '02'
      return `/Streaming/Channels/${channel}${suffix}`
    }
    if (values.vendor === 'dahua') {
      const subtype = values.stream_profile === 'main' ? '0' : '1'
      return `/cam/realmonitor?channel=${values.channel || '1'}&subtype=${subtype}`
    }
    return 'Путь собирается по вендору, если поле пустое'
  }, [values.vendor, values.channel, values.stream_profile])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const message = validateCameraForm(values, isEdit)
    if (message) {
      setError(message)
      return
    }
    setError(null)
    await onSubmit(values)
  }

  function update<K extends keyof CameraFormValues>(key: K, value: CameraFormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }))
  }

  return (
    <form className="space-y-3" noValidate onSubmit={(event) => void handleSubmit(event)}>
      {error ? <p className="text-sm text-rose-300">{error}</p> : null}
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="Название">
          <Input value={values.name} onChange={(e) => update('name', e.target.value)} />
        </Field>
        <Field label="Расположение">
          <Input value={values.location} onChange={(e) => update('location', e.target.value)} />
        </Field>
        <Field label="Вендор">
          <Select
            aria-label="Вендор"
            value={values.vendor}
            onChange={(e) => setValues((current) => applyVendorPreset(current, e.target.value as CameraVendor))}
          >
            {Object.entries(VENDOR_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Тип устройства">
          <Select value={values.device_type} onChange={(e) => update('device_type', e.target.value as DeviceType)}>
            {Object.entries(DEVICE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Хост">
          <Input value={values.host} onChange={(e) => update('host', e.target.value)} placeholder="192.168.1.64" />
        </Field>
        <Field label="Канал">
          <Input value={values.channel} onChange={(e) => update('channel', e.target.value)} />
        </Field>
        <Field label="RTSP порт">
          <Input type="number" value={values.rtsp_port} onChange={(e) => update('rtsp_port', Number(e.target.value))} />
        </Field>
        <Field label="ONVIF порт">
          <Input type="number" value={values.onvif_port} onChange={(e) => update('onvif_port', Number(e.target.value))} />
        </Field>
        <Field label="Профиль потока">
          <Select
            value={values.stream_profile}
            onChange={(e) => update('stream_profile', e.target.value as StreamProfile)}
          >
            {Object.entries(STREAM_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Частота анализа, FPS">
          <Input
            type="number"
            min={2}
            max={5}
            step={0.5}
            value={values.analysis_fps}
            onChange={(e) => update('analysis_fps', Number(e.target.value))}
          />
        </Field>
        <Field label="RTSP путь (необязательно)">
          <Input value={values.rtsp_path} onChange={(e) => update('rtsp_path', e.target.value)} placeholder={pathHint} />
        </Field>
        <Field label="Пользователь">
          <Input value={values.username} onChange={(e) => update('username', e.target.value)} autoComplete="off" />
        </Field>
        <Field label={isEdit ? 'Новый пароль (оставьте пустым, чтобы не менять)' : 'Пароль'}>
          <Input
            type="password"
            value={values.password}
            onChange={(e) => update('password', e.target.value)}
            autoComplete="new-password"
          />
        </Field>
      </div>
      <p className="text-xs text-slate-400">Ожидаемый путь: {pathHint}. Пароль камеры API не возвращает.</p>
      {isEdit ? (
        <label className="flex items-center gap-2 text-sm text-slate-300">
          <input
            type="checkbox"
            checked={values.is_enabled}
            onChange={(e) => update('is_enabled', e.target.checked)}
          />
          Камера включена
        </label>
      ) : null}
      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Отмена
        </Button>
        <Button type="submit" disabled={submitting}>
          {isEdit ? 'Сохранить' : 'Добавить камеру'}
        </Button>
      </div>
    </form>
  )
}
