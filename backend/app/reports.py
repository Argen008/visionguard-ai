"""Analytics and daily/weekly reports computed only from stored events."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Camera, Event, Report, Tenant


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def tenant_day_bounds(tenant: Tenant, day: date) -> tuple[datetime, datetime]:
    tz = ZoneInfo(tenant.timezone)
    start_local = datetime(day.year, day.month, day.day, tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def events_in_range(db: Session, tenant_id: UUID, start: datetime, end: datetime, camera_id: UUID | None = None) -> list[Event]:
    stmt = select(Event).where(
        Event.tenant_id == tenant_id,
        Event.occurred_at >= start,
        Event.occurred_at < end,
    )
    if camera_id:
        stmt = stmt.where(Event.camera_id == camera_id)
    return list(db.scalars(stmt))


def analytics_summary(
    db: Session,
    tenant: Tenant,
    start: datetime,
    end: datetime,
    camera_id: UUID | None = None,
) -> dict:
    events = events_in_range(db, tenant.id, start, end, camera_id)
    by_type: Counter[str] = Counter()
    by_severity: Counter[str] = Counter()
    by_camera_counts: dict[UUID, int] = defaultdict(int)
    by_hour: Counter[int] = Counter()
    by_day: Counter[str] = Counter()
    acknowledged = 0
    false_positive = 0
    tz = ZoneInfo(tenant.timezone)
    cameras = {c.id: c.name for c in db.scalars(select(Camera).where(Camera.tenant_id == tenant.id))}
    for event in events:
        by_type[event.event_type] += 1
        by_severity[event.severity] += 1
        by_camera_counts[event.camera_id] += 1
        local = _aware(event.occurred_at).astimezone(tz)
        by_hour[local.hour] += 1
        by_day[local.date().isoformat()] += 1
        if event.status == "acknowledged":
            acknowledged += 1
        if event.status == "false_positive":
            false_positive += 1
    return {
        "period": {"from": start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "to": end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
        "total_events": len(events),
        "by_type": dict(by_type),
        "by_severity": dict(by_severity),
        "by_camera": [
            {"camera_id": str(cid), "camera_name": cameras.get(cid, ""), "events": count}
            for cid, count in by_camera_counts.items()
        ],
        "by_hour": [{"hour": hour, "events": by_hour[hour]} for hour in range(24) if hour in by_hour],
        "by_day": [{"date": day, "events": count} for day, count in sorted(by_day.items())],
        "acknowledged": acknowledged,
        "false_positive": false_positive,
    }


def _offline_minutes(events: list[Event]) -> list[dict]:
    downtime: dict[UUID, float] = defaultdict(float)
    offline_at: dict[UUID, datetime] = {}
    for event in sorted(events, key=lambda e: e.occurred_at):
        if event.event_type == "camera_offline":
            offline_at[event.camera_id] = _aware(event.occurred_at)
        elif event.event_type == "camera_online" and event.camera_id in offline_at:
            delta = (_aware(event.occurred_at) - offline_at.pop(event.camera_id)).total_seconds() / 60.0
            downtime[event.camera_id] += max(0.0, delta)
    return [{"camera_id": str(cid), "offline_minutes": round(minutes, 2)} for cid, minutes in downtime.items()]


def build_report_data(db: Session, tenant: Tenant, start: datetime, end: datetime, previous_start: datetime, previous_end: datetime) -> dict:
    events = events_in_range(db, tenant.id, start, end)
    previous = events_in_range(db, tenant.id, previous_start, previous_end)
    summary = analytics_summary(db, tenant, start, end)
    peak_hour = None
    if summary["by_hour"]:
        peak_hour = max(summary["by_hour"], key=lambda row: row["events"])["hour"]
    comparison = None
    if previous:
        comparison = round(((len(events) - len(previous)) / len(previous)) * 100.0, 1)
    elif events:
        comparison = 100.0
    else:
        comparison = 0.0
    acknowledged = sum(1 for event in events if event.status == "acknowledged")
    false_positive = sum(1 for event in events if event.status == "false_positive")
    unacknowledged = sum(1 for event in events if event.status == "new")
    data = {
        "total_events": len(events),
        "by_type": summary["by_type"],
        "by_camera": summary["by_camera"],
        "peak_hour": peak_hour,
        "camera_downtime": _offline_minutes(events),
        "comparison_previous_period_pct": comparison,
        "acknowledged": acknowledged,
        "false_positive": false_positive,
        "unacknowledged": unacknowledged,
        "message": "Событий не зафиксировано" if not events else None,
    }
    return data


def get_or_create_report(db: Session, tenant: Tenant, report_type: str, start: datetime, end: datetime, prev_start: datetime, prev_end: datetime) -> Report:
    existing = db.scalar(
        select(Report).where(
            Report.tenant_id == tenant.id,
            Report.report_type == report_type,
            Report.period_start == start,
            Report.period_end == end,
        )
    )
    data = build_report_data(db, tenant, start, end, prev_start, prev_end)
    now = datetime.now(timezone.utc)
    if existing:
        existing.data = data
        existing.status = "ready"
        existing.generated_at = now
        db.commit()
        db.refresh(existing)
        return existing
    report = Report(
        tenant_id=tenant.id,
        report_type=report_type,
        period_start=start,
        period_end=end,
        status="ready",
        data=data,
        generated_at=now,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
