import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { EventItem } from '../api/types'
import { EventsTable } from './EventsTable'

const sampleEvent: EventItem = {
  id: 'e0e00000-0000-4000-8000-000000000001',
  tenant_id: 'a1b2c3d4-0000-4000-8000-000000000001',
  camera_id: 'c0ffee00-0000-4000-8000-000000000001',
  camera_name: 'Вход, канал 1',
  zone_id: null,
  zone_name: null,
  event_type: 'zone_intrusion',
  severity: 'warning',
  occurred_at: '2026-12-19T04:30:12Z',
  ended_at: null,
  track_ids: [17],
  person_count: 1,
  confidence: 0.87,
  status: 'new',
  source: 'live',
  media: [],
  metadata: {},
  created_at: '2026-12-19T04:30:27Z',
}

describe('events list', () => {
  it('shows an empty state when the API returns no events', () => {
    render(<EventsTable events={[]} canAck onOpen={vi.fn()} />)
    expect(screen.getByText('Событий нет')).toBeInTheDocument()
  })

  it('renders event rows from API data', () => {
    render(<EventsTable events={[sampleEvent]} canAck onOpen={vi.fn()} onAcknowledge={vi.fn()} />)
    expect(screen.getAllByText('Вход, канал 1').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Вторжение в зону').length).toBeGreaterThan(0)
    expect(screen.getAllByRole('button', { name: 'Подтвердить' }).length).toBeGreaterThan(0)
  })
})
