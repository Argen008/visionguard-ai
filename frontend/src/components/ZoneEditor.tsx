import { useRef, useState, type PointerEvent } from 'react'
import { clamp01 } from '../lib/format'
import { Button } from './ui'

export function ZoneEditor({
  points,
  onChange,
  readOnly,
  backgroundUrl,
}: {
  points: number[][]
  onChange: (points: number[][]) => void
  readOnly?: boolean
  backgroundUrl?: string | null
}) {
  const svgRef = useRef<SVGSVGElement | null>(null)
  const [dragIndex, setDragIndex] = useState<number | null>(null)
  const dragging = useRef(false)

  function toNormalized(event: PointerEvent<SVGSVGElement> | PointerEvent<SVGCircleElement>): [number, number] {
    const svg = svgRef.current
    if (!svg) return [0, 0]
    const rect = svg.getBoundingClientRect()
    const width = rect.width || 1
    const height = rect.height || 1
    const x = clamp01((event.clientX - rect.left) / width)
    const y = clamp01((event.clientY - rect.top) / height)
    return [Number(x.toFixed(4)), Number(y.toFixed(4))]
  }

  function handlePointerDown(event: PointerEvent<SVGSVGElement>) {
    if (readOnly) return
    if (dragIndex !== null) return
    event.currentTarget.setPointerCapture(event.pointerId)
    onChange([...points, toNormalized(event)])
  }

  function handlePointerMove(event: PointerEvent<SVGSVGElement>) {
    if (readOnly || dragIndex === null) return
    dragging.current = true
    const next = points.map((point, index) => (index === dragIndex ? toNormalized(event) : point))
    onChange(next)
  }

  function endDrag(event: PointerEvent<SVGSVGElement>) {
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId)
    }
    setDragIndex(null)
    dragging.current = false
  }

  const polygon = points.map((point) => `${point[0] * 100},${point[1] * 100}`).join(' ')

  return (
    <div className="space-y-2">
      <div className="relative overflow-hidden rounded-xl border border-slate-700 bg-slate-950">
        {backgroundUrl ? (
          <img src={backgroundUrl} alt="Кадр камеры" className="absolute inset-0 h-full w-full object-contain opacity-80" />
        ) : (
          <div className="absolute inset-0 bg-[linear-gradient(rgba(45,212,191,0.08)_1px,transparent_1px),linear-gradient(90deg,rgba(45,212,191,0.08)_1px,transparent_1px)] bg-[size:32px_32px]" />
        )}
        <svg
          ref={svgRef}
          viewBox="0 0 100 100"
          className="relative z-10 h-[min(56vw,360px)] min-h-[240px] w-full cursor-crosshair touch-none"
          style={{ touchAction: 'none' }}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={endDrag}
          onPointerCancel={endDrag}
        >
          {points.length >= 2 ? (
            <polygon points={polygon} fill="rgba(45,212,191,0.25)" stroke="#2dd4bf" strokeWidth="0.6" />
          ) : null}
          {points.map((point, index) => (
            <circle
              key={`${point[0]}-${point[1]}-${index}`}
              cx={point[0] * 100}
              cy={point[1] * 100}
              r="3.2"
              fill="#f8fafc"
              stroke="#0f766e"
              strokeWidth="0.6"
              onPointerDown={(event) => {
                event.stopPropagation()
                event.preventDefault()
                if (readOnly) return
                svgRef.current?.setPointerCapture(event.pointerId)
                setDragIndex(index)
              }}
            />
          ))}
        </svg>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
        <span>Координаты нормированы 0…1. Касание или клик добавляет вершину, перетаскивание двигает точку.</span>
        {!readOnly ? (
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="secondary" className="min-h-11" onClick={() => onChange(points.slice(0, -1))} disabled={!points.length}>
              Удалить точку
            </Button>
            <Button type="button" variant="ghost" className="min-h-11" onClick={() => onChange([])}>
              Очистить
            </Button>
          </div>
        ) : null}
      </div>
    </div>
  )
}
