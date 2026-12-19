"""Analytics and reports endpoints."""

from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.deps import AuthContext, require_tenant, require_tenant_or_telegram_worker
from backend.app.errors import ApiError
from backend.app.models import Report, Tenant
from backend.app.reports import analytics_summary, get_or_create_report, tenant_day_bounds

router = APIRouter(tags=["analytics"])


def _tenant(db: Session, auth: AuthContext) -> Tenant:
    tenant = db.get(Tenant, auth.tenant_id)
    if tenant is None:
        raise ApiError("not_found", "Tenant not found", 404)
    return tenant


@router.get("/analytics/summary")
def summary(
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = None,
    camera_id: UUID | None = None,
    auth: AuthContext = Depends(require_tenant_or_telegram_worker),
    db: Session = Depends(get_db),
) -> dict:
    tenant = _tenant(db, auth)
    end = to or datetime.now(timezone.utc)
    start = from_ or (end - timedelta(days=7))
    return analytics_summary(db, tenant, start, end, camera_id)


def _report_payload(report: Report, tenant: Tenant) -> dict:
    return {
        "id": str(report.id),
        "tenant_id": str(report.tenant_id),
        "report_type": report.report_type,
        "period_start": report.period_start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "period_end": report.period_end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timezone": tenant.timezone,
        "status": report.status,
        "data": report.data,
        "generated_at": report.generated_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if report.generated_at
        else None,
    }


@router.get("/reports/daily")
def daily_report(
    date_str: str = Query(..., alias="date"),
    auth: AuthContext = Depends(require_tenant_or_telegram_worker),
    db: Session = Depends(get_db),
) -> dict:
    tenant = _tenant(db, auth)
    day = date.fromisoformat(date_str)
    start, end = tenant_day_bounds(tenant, day)
    prev_start, prev_end = tenant_day_bounds(tenant, day - timedelta(days=1))
    report = get_or_create_report(db, tenant, "daily", start, end, prev_start, prev_end)
    return _report_payload(report, tenant)


@router.get("/reports/weekly")
def weekly_report(
    week_start: str,
    auth: AuthContext = Depends(require_tenant_or_telegram_worker),
    db: Session = Depends(get_db),
) -> dict:
    tenant = _tenant(db, auth)
    day = date.fromisoformat(week_start)
    start, _ = tenant_day_bounds(tenant, day)
    end, _ = tenant_day_bounds(tenant, day + timedelta(days=7))
    prev_start, _ = tenant_day_bounds(tenant, day - timedelta(days=7))
    report = get_or_create_report(db, tenant, "weekly", start, end, prev_start, start)
    return _report_payload(report, tenant)


@router.get("/reports/{report_id}/export")
def export_report(
    report_id: UUID,
    format: str = Query("csv"),
    auth: AuthContext = Depends(require_tenant),
    db: Session = Depends(get_db),
):
    report = db.get(Report, report_id)
    if report is None or report.tenant_id != auth.tenant_id:
        raise ApiError("not_found", "Report not found", 404)
    data = report.data or {}
    if format == "csv":
        lines = ["metric,value", f"total_events,{data.get('total_events', 0)}"]
        for key, value in (data.get("by_type") or {}).items():
            lines.append(f"type_{key},{value}")
        body = "\n".join(lines) + "\n"
        return PlainTextResponse(body, media_type="text/csv")
    if format == "pdf":
        # Minimal PDF without extra GPL libraries: a simple text PDF.
        text = f"VisionGuard report {report.report_type}\\nEvents: {data.get('total_events', 0)}"
        content = f"""%PDF-1.1
1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj
2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj
3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources<< /Font<< /F1 5 0 R >> >> >>endobj
4 0 obj<< /Length {len(text) + 32} >>stream
BT /F1 12 Tf 72 720 Td ({text}) Tj ET
endstream
endobj
5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj
xref
0 6
trailer<< /Root 1 0 R /Size 6 >>
startxref
0
%%EOF
"""
        return Response(content.encode("latin-1", errors="replace"), media_type="application/pdf")
    raise ApiError("invalid_request", "format must be pdf or csv", 400)
