"""Zone intrusion, loitering, line-crossing, schedule, and cooldown rule engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from services.cv.geometry import normalize_point, point_in_polygon, segments_intersect
from services.cv.tracker import Track
from shared.contracts.config import ZoneConfigDTO
from shared.models.enums import EventType, RuleType, Severity


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(":")[:2]
    return time(int(hour), int(minute))


def schedule_active(schedule: dict[str, Any] | None, when: datetime, tz_name: str) -> bool:
    if not schedule:
        return True
    local = when.astimezone(ZoneInfo(tz_name)) if when.tzinfo else when.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(tz_name))
    days = schedule.get("days")
    if days and local.isoweekday() not in days:
        return False
    start_s = schedule.get("from")
    end_s = schedule.get("to")
    if not start_s or not end_s:
        return True
    start = _parse_hhmm(start_s)
    end = _parse_hhmm(end_s)
    current = local.time()
    if start <= end:
        return start <= current <= end
    # Overnight window, e.g. 20:00–08:00
    return current >= start or current <= end


@dataclass
class RuleEvent:
    event_type: EventType
    severity: Severity
    zone_id: UUID
    track_ids: list[int]
    person_count: int
    confidence: float | None
    occurred_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)


class RuleEngine:
    def __init__(self, timezone_name: str = "UTC") -> None:
        self.timezone_name = timezone_name
        self._inside: dict[tuple[int, str], datetime] = {}
        self._last_fire: dict[tuple[str, str, int], datetime] = {}
        self._prev_points: dict[int, tuple[float, float]] = {}

    def evaluate(
        self,
        tracks: list[Track],
        zones: list[ZoneConfigDTO],
        *,
        frame_width: int,
        frame_height: int,
        occurred_at: datetime,
    ) -> list[RuleEvent]:
        events: list[RuleEvent] = []
        active_keys: set[tuple[int, str]] = set()
        for zone in zones:
            if not zone.is_enabled:
                continue
            if not schedule_active(zone.schedule, occurred_at, self.timezone_name):
                continue
            polygon = [(float(p[0]), float(p[1])) for p in zone.polygon]
            cooldown = float(zone.params.get("cooldown_seconds", 60))
            min_dwell = float(zone.params.get("min_dwell_seconds", 0))
            loiter_seconds = float(zone.params.get("loiter_seconds", zone.params.get("min_dwell_seconds", 10)))
            occupants: list[Track] = []
            for track in tracks:
                nx, ny = normalize_point(*track.bottom_center, frame_width, frame_height)
                key = (track.track_id, str(zone.zone_id))
                rule = zone.rule_type
                if rule == RuleType.LINE_CROSS or rule == "line_cross":
                    if len(polygon) >= 2:
                        prev = self._prev_points.get(track.track_id)
                        if prev and segments_intersect(prev, (nx, ny), polygon[0], polygon[1]):
                            if self._cooldown_ok(str(zone.zone_id), "line_crossed", track.track_id, occurred_at, cooldown):
                                events.append(
                                    RuleEvent(
                                        event_type=EventType.LINE_CROSSED,
                                        severity=Severity.WARNING,
                                        zone_id=zone.zone_id,
                                        track_ids=[track.track_id],
                                        person_count=1,
                                        confidence=track.confidence,
                                        occurred_at=occurred_at,
                                    )
                                )
                    continue
                inside = point_in_polygon(nx, ny, polygon)
                if not inside:
                    self._inside.pop(key, None)
                    continue
                occupants.append(track)
                active_keys.add(key)
                entered_at = self._inside.setdefault(key, occurred_at)
                dwell = (occurred_at - entered_at).total_seconds()
                if rule in {RuleType.INTRUSION, "intrusion", RuleType.PRESENCE, "presence"}:
                    if dwell >= min_dwell and self._cooldown_ok(
                        str(zone.zone_id), "zone_intrusion", track.track_id, occurred_at, cooldown
                    ):
                        event_type = EventType.ZONE_INTRUSION
                        severity = Severity.WARNING
                        if zone.schedule:
                            event_type = EventType.AFTER_HOURS_PRESENCE
                        events.append(
                            RuleEvent(
                                event_type=event_type,
                                severity=severity,
                                zone_id=zone.zone_id,
                                track_ids=[track.track_id],
                                person_count=1,
                                confidence=track.confidence,
                                occurred_at=occurred_at,
                                metadata={"dwell_seconds": dwell},
                            )
                        )
                elif rule in {RuleType.LOITERING, "loitering"}:
                    if dwell >= loiter_seconds and self._cooldown_ok(
                        str(zone.zone_id), "loitering", track.track_id, occurred_at, cooldown
                    ):
                        events.append(
                            RuleEvent(
                                event_type=EventType.LOITERING,
                                severity=Severity.WARNING,
                                zone_id=zone.zone_id,
                                track_ids=[track.track_id],
                                person_count=1,
                                confidence=track.confidence,
                                occurred_at=occurred_at,
                                metadata={"dwell_seconds": dwell},
                            )
                        )
            if zone.rule_type in {RuleType.COUNT, "count"} and occupants:
                threshold = int(zone.params.get("min_count", 1))
                if len(occupants) >= threshold and self._cooldown_ok(
                    str(zone.zone_id), "count", 0, occurred_at, cooldown
                ):
                    events.append(
                        RuleEvent(
                            event_type=EventType.PERSON_DETECTED,
                            severity=Severity.INFO,
                            zone_id=zone.zone_id,
                            track_ids=[t.track_id for t in occupants],
                            person_count=len(occupants),
                            confidence=max(t.confidence for t in occupants),
                            occurred_at=occurred_at,
                        )
                    )
        for track in tracks:
            nx, ny = normalize_point(*track.bottom_center, frame_width, frame_height)
            self._prev_points[track.track_id] = (nx, ny)
        stale = [key for key in self._inside if key not in active_keys]
        for key in stale:
            self._inside.pop(key, None)
        return events

    def _cooldown_ok(
        self, zone_id: str, kind: str, track_id: int, now: datetime, cooldown: float
    ) -> bool:
        key = (zone_id, kind, track_id)
        last = self._last_fire.get(key)
        if last is not None and (now - last).total_seconds() < cooldown:
            return False
        self._last_fire[key] = now
        return True
