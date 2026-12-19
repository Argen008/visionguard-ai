#!/usr/bin/env python3
"""Scan VisionGuard AI dependencies for commercially banned licenses.

Fails with a non-zero exit code if any banned package or license appears:
``ultralytics``, AGPL, GPL (LGPL is allowed), SSPL.

Scans:
- ``pyproject.toml`` declared Python dependencies
- ``frontend/package.json`` declared npm dependencies
- installed Python distributions (when present)
- ``frontend/package-lock.json`` and ``frontend/node_modules`` (when present)
- Python/TypeScript sources for ``ultralytics`` imports
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Iterable

try:
    import tomllib
except ImportError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib  # type: ignore[no-redef]


BANNED_PACKAGES = {
    "ultralytics",
    "ultralytics-thop",
    "yolov5",
    "yolov7",
    "yolov8",
    "yolov9",
    "yolov10",
    "yolov11",
    "yolo-v5",
    "yolo-v8",
}

# Licenses that are commercially unsafe for a closed-source product.
# LGPL is intentionally NOT matched here: it is conditionally allowed.
_AGPL_RE = re.compile(r"\bAGPL\b|AFFERO\s+GENERAL\s+PUBLIC", re.IGNORECASE)
_SSPL_RE = re.compile(r"\bSSPL\b|SERVER\s+SIDE\s+PUBLIC", re.IGNORECASE)
_GPL_RE = re.compile(
    r"(?<!L)GPL(?:V?\d(?:\.\d+)?)?|\bGNU\s+GENERAL\s+PUBLIC\s+LICENSE\b",
    re.IGNORECASE,
)
_LGPL_STRIP_RE = re.compile(
    r"LGPL(?:V?\d(?:\.\d+)?)?|LESSER\s+GENERAL\s+PUBLIC(?:\s+LICENSE)?",
    re.IGNORECASE,
)

SKIP_DIR_NAMES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    "htmlcov",
}


@dataclass
class Finding:
    source: str
    name: str
    license: str
    reason: str


@dataclass
class ScanReport:
    checked: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def fail(self, source: str, name: str, license_name: str, reason: str) -> None:
        self.findings.append(Finding(source, name, license_name, reason))


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def normalize_pkg_name(name: str) -> str:
    raw = name.strip()
    raw = raw.split("[", 1)[0]
    raw = re.split(r"[<>=!~; ]", raw, maxsplit=1)[0]
    return raw.strip().lower().replace("_", "-")


def license_is_banned(license_name: str) -> str | None:
    text = (license_name or "").strip()
    if not text:
        return None
    if _AGPL_RE.search(text):
        return "AGPL license is forbidden for commercial closed-source distribution"
    if _SSPL_RE.search(text):
        return "SSPL license is forbidden"
    stripped = _LGPL_STRIP_RE.sub(" ", text)
    if _GPL_RE.search(stripped):
        return "GPL license is forbidden for commercial closed-source distribution"
    return None


def package_is_banned(name: str) -> str | None:
    normalized = normalize_pkg_name(name)
    if normalized in BANNED_PACKAGES or normalized.startswith("ultralytics"):
        return f"banned package '{normalized}' (AGPL/GPL YOLO stack)"
    return None


def parse_pyproject(path: Path) -> list[str]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    project = data.get("project") or {}
    names: list[str] = []
    for dep in project.get("dependencies") or []:
        names.append(normalize_pkg_name(str(dep)))
    optional = project.get("optional-dependencies") or {}
    for group in optional.values():
        for dep in group:
            names.append(normalize_pkg_name(str(dep)))
    return [n for n in names if n]


def parse_package_json(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        names.extend((data.get(section) or {}).keys())
    return names


def python_dist_license(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    parts: list[str] = []
    for key in ("License-Expression", "License"):
        value = meta.get(key)
        if value and value.strip() and value.strip().upper() not in {"UNKNOWN", "NONE"}:
            parts.append(value.strip())
    for classifier in meta.get_all("Classifier") or []:
        if classifier.startswith("License"):
            parts.append(classifier)
    return " | ".join(dict.fromkeys(parts))


def scan_declared_python(root: Path, report: ScanReport) -> None:
    path = root / "pyproject.toml"
    if not path.is_file():
        report.fail("pyproject.toml", "pyproject.toml", "", "file is missing")
        return
    for name in parse_pyproject(path):
        report.checked.append(f"pyproject:{name}")
        reason = package_is_banned(name)
        if reason:
            report.fail("pyproject.toml", name, "", reason)


def scan_declared_npm(root: Path, report: ScanReport) -> None:
    path = root / "frontend" / "package.json"
    if not path.is_file():
        report.fail("frontend/package.json", "package.json", "", "file is missing")
        return
    for name in parse_package_json(path):
        report.checked.append(f"package.json:{name}")
        reason = package_is_banned(name)
        if reason:
            report.fail("frontend/package.json", name, "", reason)


def _requirement_name(req: str) -> str | None:
    text = req.strip()
    if not text or text.startswith("extra =="):
        return None
    # Skip extras markers such as `foo; extra == "dev"` only when evaluating base deps.
    name = re.split(r"[<>=!~;\[]", text, maxsplit=1)[0].strip()
    return normalize_pkg_name(name) if name else None


def project_python_closure(declared: list[str]) -> dict[str, metadata.Distribution]:
    """Return installed distributions reachable from declared project dependencies."""
    wanted = {normalize_pkg_name(name) for name in declared}
    found: dict[str, metadata.Distribution] = {}
    queue = list(wanted)
    seen: set[str] = set()
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            # Try underscore/dash variants used by some projects.
            alt = name.replace("-", "_")
            try:
                dist = metadata.distribution(alt)
            except metadata.PackageNotFoundError:
                continue
        found[normalize_pkg_name(dist.metadata["Name"] or name)] = dist
        for req in dist.requires or []:
            if "extra ==" in req:
                continue
            child = _requirement_name(req)
            if child and child not in seen:
                queue.append(child)
    return found


def scan_installed_python(root: Path, report: ScanReport) -> None:
    declared = parse_pyproject(root / "pyproject.toml") if (root / "pyproject.toml").is_file() else []
    installed = project_python_closure(declared)
    missing = [name for name in declared if name not in installed and name.replace("-", "_") not in installed]
    for name, dist in sorted(installed.items()):
        license_name = python_dist_license(dist)
        report.checked.append(f"python-installed:{name}")
        banned_pkg = package_is_banned(name)
        if banned_pkg:
            report.fail("installed-python", name, license_name, banned_pkg)
        banned_lic = license_is_banned(license_name)
        if banned_lic:
            report.fail("installed-python", name, license_name, banned_lic)
    if not installed:
        report.notes.append("Declared Python packages are not installed; scanned names from pyproject.toml only.")
    else:
        report.notes.append(f"Inspected {len(installed)} installed Python distributions from the project dependency tree.")
    if missing:
        report.notes.append("Declared but not installed: " + ", ".join(sorted(missing)))


def _npm_license_from_package_json(path: Path) -> tuple[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    name = str(data.get("name") or path.parent.name)
    license_field = data.get("license") or data.get("licenses") or ""
    if isinstance(license_field, list):
        license_name = " OR ".join(
            item.get("type", str(item)) if isinstance(item, dict) else str(item) for item in license_field
        )
    elif isinstance(license_field, dict):
        license_name = str(license_field.get("type") or license_field)
    else:
        license_name = str(license_field)
    return name, license_name


def scan_package_lock(root: Path, report: ScanReport) -> None:
    path = root / "frontend" / "package-lock.json"
    if not path.is_file():
        report.notes.append("frontend/package-lock.json is absent; skipped lockfile license scan.")
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    packages = data.get("packages") or {}
    scanned = 0
    for pkg_path, meta in packages.items():
        if not pkg_path:
            continue
        name = pkg_path.split("node_modules/")[-1]
        license_name = str(meta.get("license") or "")
        scanned += 1
        report.checked.append(f"package-lock:{name}")
        banned_pkg = package_is_banned(name)
        if banned_pkg:
            report.fail("frontend/package-lock.json", name, license_name, banned_pkg)
        banned_lic = license_is_banned(license_name)
        if banned_lic:
            report.fail("frontend/package-lock.json", name, license_name, banned_lic)
    report.notes.append(f"Inspected {scanned} packages in frontend/package-lock.json.")


def scan_node_modules(root: Path, report: ScanReport) -> None:
    modules = root / "frontend" / "node_modules"
    if not modules.is_dir():
        report.notes.append("frontend/node_modules is absent; skipped installed npm scan.")
        return
    scanned = 0
    for package_json in modules.rglob("package.json"):
        if any(part in {".bin"} for part in package_json.parts):
            continue
        try:
            name, license_name = _npm_license_from_package_json(package_json)
        except (OSError, json.JSONDecodeError):
            continue
        scanned += 1
        report.checked.append(f"node_modules:{name}")
        banned_pkg = package_is_banned(name)
        if banned_pkg:
            report.fail("frontend/node_modules", name, license_name, banned_pkg)
        banned_lic = license_is_banned(license_name)
        if banned_lic:
            report.fail("frontend/node_modules", name, license_name, banned_lic)
    report.notes.append(f"Inspected {scanned} installed npm package manifests.")


def iter_source_files(root: Path) -> Iterable[Path]:
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.suffix.lower() in {".py", ".ts", ".tsx", ".js", ".jsx", ".toml", ".json"}:
            yield path


def scan_sources_for_banned_imports(root: Path, report: ScanReport) -> None:
    pattern = re.compile(r"\b(ultralytics|yolov5|yolov8|yolov11)\b", re.IGNORECASE)
    hits = 0
    for path in iter_source_files(root):
        # Policy documents mention the ban; they are not usages.
        if path.suffix.lower() in {".md"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if path.name in {"check_licenses.py", "LICENSE_AUDIT.md", "SECURITY_AUDIT.md", "DEPENDENCIES.md"}:
            continue
        if "security" in path.parts and path.suffix.lower() in {".py", ".md"}:
            # Allow the scanner and audit docs to mention banned names.
            if path.name in {"check_licenses.py", "test_security.py"}:
                continue
        for match in pattern.finditer(text):
            # Comments that forbid the package are not usages.
            line_start = text.rfind("\n", 0, match.start()) + 1
            line_end = text.find("\n", match.end())
            line = text[line_start : line_end if line_end != -1 else None]
            lowered = line.lower()
            if any(token in lowered for token in ("forbid", "запрещ", "do not", "не использ", "agpl")):
                continue
            hits += 1
            rel = path.relative_to(root).as_posix()
            report.fail(rel, match.group(1), "", "banned package referenced in source")
    if hits == 0:
        report.notes.append("No ultralytics/YOLOv5/v8/v11 imports found in sources.")


def scan_model_manifest(root: Path, report: ScanReport) -> None:
    path = root / "services" / "cv" / "models" / "manifest.json"
    if not path.is_file():
        report.notes.append("services/cv/models/manifest.json is missing.")
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    for model in data.get("models") or []:
        name = str(model.get("name") or "unknown")
        license_name = str(model.get("license") or "")
        report.checked.append(f"model:{name}")
        banned_lic = license_is_banned(license_name)
        if banned_lic:
            report.fail("services/cv/models/manifest.json", name, license_name, banned_lic)
        source = str(model.get("source") or "").lower()
        if "ultralytics" in source:
            report.fail(
                "services/cv/models/manifest.json",
                name,
                license_name,
                "model source points to ultralytics (AGPL weights)",
            )


def run_scan(root: Path | None = None) -> ScanReport:
    root = root or repo_root()
    report = ScanReport()
    scan_declared_python(root, report)
    scan_declared_npm(root, report)
    scan_installed_python(root, report)
    scan_package_lock(root, report)
    scan_node_modules(root, report)
    scan_sources_for_banned_imports(root, report)
    scan_model_manifest(root, report)
    return report


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    root = repo_root()
    if argv:
        root = Path(argv[0]).resolve()
    report = run_scan(root)
    print("VisionGuard AI license scan")
    print(f"Repository: {root}")
    for note in report.notes:
        print(f"NOTE: {note}")
    print(f"Checked entries: {len(report.checked)}")
    if report.findings:
        print(f"FAILED: {len(report.findings)} banned package/license finding(s):")
        for finding in report.findings:
            license_bit = f" license={finding.license!r}" if finding.license else ""
            print(f"  - [{finding.source}] {finding.name}{license_bit}: {finding.reason}")
        return 1
    print("OK: no ultralytics / AGPL / GPL packages or licenses found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
