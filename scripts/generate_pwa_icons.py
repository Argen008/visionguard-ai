"""Generate VisionGuard AI PWA icons (PNG + SVG) with the Python standard library."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "public" / "icons"

BG = (7, 17, 28, 255)
TEAL = (45, 212, 191, 255)
TEAL_DIM = (15, 118, 110, 255)
WHITE = (248, 250, 252, 255)
SKY = (56, 189, 248, 255)


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path: Path, width: int, height: int, pixels: bytes) -> None:
    raw = b"".join(b"\x00" + pixels[y * width * 4 : (y + 1) * width * 4] for y in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b"")
    )


def _blend(dst: tuple[int, int, int, int], src: tuple[int, int, int, int], alpha: float) -> tuple[int, int, int, int]:
    a = max(0.0, min(1.0, alpha)) * (src[3] / 255)
    inv = 1.0 - a
    return (
        int(dst[0] * inv + src[0] * a),
        int(dst[1] * inv + src[1] * a),
        int(dst[2] * inv + src[2] * a),
        255,
    )


def _set(buf: bytearray, size: int, x: int, y: int, color: tuple[int, int, int, int], alpha: float = 1.0) -> None:
    if x < 0 or y < 0 or x >= size or y >= size:
        return
    i = (y * size + x) * 4
    current = (buf[i], buf[i + 1], buf[i + 2], buf[i + 3])
    mixed = _blend(current, color, alpha)
    buf[i : i + 4] = bytes(mixed)


def _fill_circle(buf: bytearray, size: int, cx: float, cy: float, radius: float, color: tuple[int, int, int, int]) -> None:
    r2 = radius * radius
    min_x = max(0, int(cx - radius - 1))
    max_x = min(size - 1, int(cx + radius + 1))
    min_y = max(0, int(cy - radius - 1))
    max_y = min(size - 1, int(cy + radius + 1))
    for y in range(min_y, max_y + 1):
        for x in range(min_x, max_x + 1):
            dx = x + 0.5 - cx
            dy = y + 0.5 - cy
            dist = (dx * dx + dy * dy) ** 0.5
            edge = radius - dist
            if edge >= 1:
                _set(buf, size, x, y, color, 1.0)
            elif edge > 0:
                _set(buf, size, x, y, color, edge)


def _fill_round_rect(
    buf: bytearray,
    size: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    color: tuple[int, int, int, int],
) -> None:
    for y in range(size):
        for x in range(size):
            px = x + 0.5
            py = y + 0.5
            cx = min(max(px, x0 + radius), x1 - radius)
            cy = min(max(py, y0 + radius), y1 - radius)
            dx = px - cx
            dy = py - cy
            inside_box = x0 <= px <= x1 and y0 <= py <= y1
            dist = (dx * dx + dy * dy) ** 0.5
            if inside_box and (x0 + radius <= px <= x1 - radius or y0 + radius <= py <= y1 - radius or dist <= radius):
                edge = 1.0 if dist <= radius - 1 or (x0 + radius <= px <= x1 - radius or y0 + radius <= py <= y1 - radius) else max(0.0, radius - dist)
                if edge > 0:
                    _set(buf, size, x, y, color, min(1.0, edge if dist > radius - 1 else 1.0))


def render_icon(size: int) -> bytes:
    buf = bytearray(size * size * 4)
    for i in range(0, len(buf), 4):
        buf[i : i + 4] = bytes(BG)

    pad = size * 0.08
    _fill_round_rect(buf, size, pad, pad, size - pad, size - pad, size * 0.18, (13, 27, 42, 255))

    cx = cy = size / 2
    _fill_circle(buf, size, cx, cy, size * 0.30, TEAL_DIM)
    _fill_circle(buf, size, cx, cy, size * 0.24, TEAL)
    _fill_circle(buf, size, cx, cy, size * 0.13, BG)
    _fill_circle(buf, size, cx, cy, size * 0.07, SKY)
    _fill_circle(buf, size, cx - size * 0.03, cy - size * 0.03, size * 0.025, WHITE)
    return bytes(buf)


SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="VisionGuard AI">
  <rect width="512" height="512" rx="96" fill="#07111c"/>
  <rect x="40" y="40" width="432" height="432" rx="88" fill="#0d1b2a"/>
  <circle cx="256" cy="256" r="154" fill="#0f766e"/>
  <circle cx="256" cy="256" r="122" fill="#2dd4bf"/>
  <circle cx="256" cy="256" r="66" fill="#07111c"/>
  <circle cx="256" cy="256" r="36" fill="#38bdf8"/>
  <circle cx="240" cy="240" r="12" fill="#f8fafc"/>
</svg>
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "icon.svg").write_text(SVG, encoding="utf-8")
    (ROOT / "frontend" / "public" / "favicon.svg").write_text(SVG, encoding="utf-8")
    for size, name in ((180, "apple-touch-icon.png"), (192, "icon-192.png"), (512, "icon-512.png")):
        write_png(OUT / name, size, size, render_icon(size))
    print(f"Wrote PWA icons to {OUT}")


if __name__ == "__main__":
    main()
