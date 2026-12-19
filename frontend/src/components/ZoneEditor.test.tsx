import { render } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ZoneEditor } from './ZoneEditor'

describe('zone editor', () => {
  it('uses pointer events and disables touch scrolling for phone editing', () => {
    const { container } = render(<ZoneEditor points={[[0.2, 0.2], [0.8, 0.2], [0.5, 0.8]]} onChange={vi.fn()} />)
    const svg = container.querySelector('svg')
    expect(svg).not.toBeNull()
    expect(svg).toHaveStyle({ touchAction: 'none' })
    expect(svg?.getAttribute('class') || '').toContain('touch-none')
  })
})
