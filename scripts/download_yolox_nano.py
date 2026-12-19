#!/usr/bin/env python3
"""Download official YOLOX-Nano ONNX weights (Apache-2.0) and record SHA-256.

This script does not use ultralytics. Converted Ultralytics weights are forbidden.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

# Official Megvii YOLOX ONNX demo weights (Apache-2.0).
DEFAULT_URL = (
    "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx"
)
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST = ROOT / "services" / "cv" / "models" / "yolox_nano.onnx"
MANIFEST = ROOT / "services" / "cv" / "models" / "manifest.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {url}")
    urllib.request.urlretrieve(url, dest)  # noqa: S310 — official GitHub release URL
    print(f"Saved {dest} ({dest.stat().st_size} bytes)")


def update_manifest(digest: str, dest: Path) -> None:
    data = {"models": []}
    if MANIFEST.is_file():
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    found = False
    for model in data.get("models", []):
        if model.get("name") == "yolox_nano":
            model["sha256"] = digest
            model["filename"] = dest.name
            model["license"] = "Apache-2.0"
            found = True
    if not found:
        data.setdefault("models", []).append(
            {
                "name": "yolox_nano",
                "filename": dest.name,
                "source": DEFAULT_URL,
                "license": "Apache-2.0",
                "sha256": digest,
            }
        )
    MANIFEST.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Download YOLOX-Nano ONNX (Apache-2.0)")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    args = parser.parse_args()
    try:
        download(args.url, args.dest)
    except Exception as exc:  # noqa: BLE001
        print(f"Download failed: {exc}", file=sys.stderr)
        print(
            "Export YOLOX-Nano to ONNX from the official Apache-2.0 Megvii repository "
            "and place the file at services/cv/models/yolox_nano.onnx",
            file=sys.stderr,
        )
        return 1
    digest = sha256_file(args.dest)
    update_manifest(digest, args.dest)
    print(f"SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
