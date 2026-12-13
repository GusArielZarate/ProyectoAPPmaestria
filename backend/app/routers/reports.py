"""Reportes PDF/Excel generados en vivo desde la base de datos."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..access import get_enrollment_or_403, scope_enrollments
from ..audit import log_action
from ..database import get_db
from ..models import AuditLog, Enrollment, EnrollmentStatus, FollowUp, Role, User
from ..security import STAFF, get_current_user, require_roles
from ..services import reports as R
from ..services.progress import compute_progress
from .enrollments import list_scoped

router = APIRouter(prefix="/api/reports", tags=["Reportes"])
PDF, XLSX = "application/pdf", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _file(content: bytes, fmt: str, name: str) -> Response:
    return Response(content, media_type=PDF if fmt == "pdf" else XLSX, headers={
        "Content-Disposition": f'attachment; filename="{name}.{fmt}"', "Cache-Control": "no-store"})


def _log(db, user, meta: R.ReportMeta, fmt: str, **kw):
    log_action(db, user, "report_generated", "report", None, f"Generó '{meta.title}' ({fmt.upper()}) N.º {meta.id}",
               data={"report_id": meta.id, "format": fmt, "filters": {k: str(v) for k, v in meta.filters.items()}},
               **kw)
    db.commit()


@router.get("/applicant/{enrollment_id}")
def applicant_report(enrollment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Reporte individual del postulante (PDF). El postulante puede descargar el suyo."""
    e = get_enrollment_or_403(db, user, enrollment_id)
    p = compute_progress(db, e)
    history = db.scalars(select(AuditLog).where(AuditLog.enrollment_id == e.id)
                         .order_by(AuditLog.timestamp, AuditLog.id)).all()
    meta = R.ReportMeta("Reporte individual del postulante", user, {"inscripción": e.id},
                        "tablas users, applicant_profiles, enrollments, courses, activities, evidences, "
                        "followups y audit_logs")
    pdf = R.applicant_pdf(meta, e, p, history)
    _log(db, user, meta, "pdf", applicant_id=e.applicant_id, enrollment_id=e.id)
    return _file(pdf, "pdf", f"reporte_postulante_{e.id}")


@router.get("/matrix")
def matrix_report(format: str = Query("xlsx", pattern="^(pdf|xlsx)$"), program_id: int | None = None,
                  call_id: int | None = None, tutor_id: int | None = None,
                  status: EnrollmentStatus | None = None, risk: str | None = Query(None, pattern="^(low|medium|high)$"),
                  user: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    """Matriz consolidada de seguimiento (Excel o PDF)."""
    rows = list_scoped(db, user, program_id=program_id, call_id=call_id, tutor_id=tutor_id, status_=status, risk=risk)
    meta = R.ReportMeta("Matriz consolidada de seguimiento", user,
                        {"programa": program_id, "convocatoria": call_id, "tutor": tutor_id,
                         "estado": status.value if status else None, "riesgo": risk},
                        "tablas enrollments, users, calls, programs, activities, evidences y followups (cálculo en vivo)")
    content = R.matrix_pdf(meta, rows) if format == "pdf" else R.matrix_xlsx(meta, rows)
    _log(db, user, meta, format)
    return _file(content, format, f"matriz_seguimiento_{date.today():%Y%m%d}")


@router.get("/traceability")
def traceability_report(format: str = Query("xlsx", pattern="^(pdf|xlsx)$"), enrollment_id: int | None = None,
                        tutor_id: int | None = None, include_audit: bool = True,
                        user: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    """Informe de trazabilidad de seguimientos (+ bitácora de acciones relacionadas)."""
    scope = scope_enrollments(select(Enrollment.id), user)
    stmt = select(FollowUp).where(FollowUp.enrollment_id.in_(scope))
    astmt = select(AuditLog).where(AuditLog.enrollment_id.in_(scope))
    if enrollment_id:
        get_enrollment_or_403(db, user, enrollment_id)
        stmt = stmt.where(FollowUp.enrollment_id == enrollment_id)
        astmt = astmt.where(AuditLog.enrollment_id == enrollment_id)
    if tutor_id:
        stmt = stmt.where(FollowUp.tutor_id == tutor_id)
        astmt = astmt.where(AuditLog.actor_id == tutor_id)
    followups = db.scalars(stmt.order_by(FollowUp.contact_at, FollowUp.id)).all()
    audit_rows = db.scalars(astmt.order_by(AuditLog.timestamp, AuditLog.id)).all() if include_audit else None
    meta = R.ReportMeta("Informe de trazabilidad", user, {"inscripción": enrollment_id, "tutor": tutor_id},
                        "tablas followups, enrollments, users y audit_logs")
    content = R.trace_pdf(meta, followups, audit_rows) if format == "pdf" else R.trace_xlsx(meta, followups, audit_rows)
    _log(db, user, meta, format, enrollment_id=enrollment_id)
    return _file(content, format, f"trazabilidad_{date.today():%Y%m%d}")


@router.get("/audit")
def audit_report(format: str = Query("xlsx", pattern="^(pdf|xlsx)$"), user: User = Depends(require_roles(Role.admin)),
                 db: Session = Depends(get_db)):
    """Exportación completa de la bitácora de auditoría (solo administrador)."""
    rows = db.scalars(select(AuditLog).order_by(AuditLog.timestamp, AuditLog.id)).all()
    meta = R.ReportMeta("Bitácora de auditoría", user, {}, "tabla audit_logs")
    content = R.trace_pdf(meta, [], rows) if format == "pdf" else R.trace_xlsx(meta, [], rows)
    _log(db, user, meta, format)
    return _file(content, format, f"bitacora_{date.today():%Y%m%d}")
