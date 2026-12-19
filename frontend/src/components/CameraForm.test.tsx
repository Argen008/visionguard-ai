import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { CameraForm } from './CameraForm'

describe('camera form', () => {
  it('applies Hikvision and Dahua vendor presets', async () => {
    const user = userEvent.setup()
    render(<CameraForm onSubmit={vi.fn()} onCancel={vi.fn()} />)

    expect(screen.getByText(/Streaming\/Channels\/102/)).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Вендор'), 'dahua')
    expect(screen.getByText(/cam\/realmonitor\?channel=1&subtype=1/)).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Вендор'), 'generic_rtsp')
    expect(screen.getByDisplayValue('/stream1')).toBeInTheDocument()
  })

  it('validates required fields before submit', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn()
    render(<CameraForm onSubmit={onSubmit} onCancel={vi.fn()} />)
    await user.click(screen.getByRole('button', { name: 'Добавить камеру' }))
    expect(await screen.findByText('Укажите название камеры')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })
})
