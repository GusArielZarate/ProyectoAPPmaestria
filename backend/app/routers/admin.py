"""Bitácora de auditoría, criterios de riesgo, alertas y notificaciones."""
from datetime import date, datetime, time

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import schemas
from ..access import scope_enrollments
from ..audit import log_action
from ..database import get_db
from ..models import AuditLog, Enrollment, Notification, Role, User
from ..security import MANAGERS, STAFF, get_current_user, require_roles
from ..services.alerts import run_deadline_alerts
from ..services.progress import get_risk_settings

router = APIRouter(prefix="/api", tags=["Auditoría, riesgo y alertas"])


@router.get("/audit", response_model=schemas.Page[schemas.AuditOut])
def audit_log(action: str | None = None, actor_id: int | None = None, enrollment_id: int | None = None,
              date_from: date | None = None, date_to: date | None = None, q: str | None = None,
              skip: int = 0, limit: int = Query(100, le=1000),
              user: User = Depends(require_roles(*MANAGERS)), db: Session = Depends(get_db)):
    """Administrador: bitácora completa. Coordinador: acciones sobre postulantes de sus programas."""
    stmt = select(AuditLog)
    if user.role == Role.coordinator:
        stmt = stmt.where(or_(AuditLog.enrollment_id.in_(scope_enrollments(select(Enrollment.id), user)),
                              AuditLog.actor_id == user.id))
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if enrollment_id:
        stmt = stmt.where(AuditLog.enrollment_id == enrollment_id)
    if date_from:
        stmt = stmt.where(AuditLog.timestamp >= datetime.combine(date_from, time.min))
    if date_to:
        stmt = stmt.where(AuditLog.timestamp <= datetime.combine(date_to, time.max))
    if q:
        stmt = stmt.where(AuditLog.description.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).offset(skip).limit(limit)).all()
    return {"items": items, "total": total}


@router.get("/risk-settings", response_model=schemas.RiskSettingsIO)
def read_risk_settings(_: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    rs = get_risk_settings(db)
    db.commit()
    return rs


@router.put("/risk-settings", response_model=schemas.RiskSettingsIO)
def update_risk_settings(data: schemas.RiskSettingsIO, user: User = Depends(require_roles(*MANAGERS)),
                         db: Session = Depends(get_db)):
    rs = get_risk_settings(db)
    before = schemas.RiskSettingsIO.model_validate(rs).model_dump()
    for k, v in data.model_dump().items():
        setattr(rs, k, v)
    rs.updated_by_id = user.id
    log_action(db, user, "risk_settings_updated", "risk_settings", 1, "Actualizó los criterios del semáforo de riesgo",
               data={"before": before, "after": data.model_dump()})
    db.commit()
    return rs


@router.post("/alerts/run")
def run_alerts(as_of: datetime | None = None, user: User = Depends(require_roles(*MANAGERS)),
               db: Session = Depends(get_db)):
    """Ejecuta el proceso de alertas de vencimiento ahora (lo corre también el planificador diario).

    `as_of` permite simular otra fecha para la demostración y la validación.
    """
    log_action(db, user, "alerts_run", "system", None,
               f"Ejecutó manualmente el proceso de alertas{f' con fecha simulada {as_of}' if as_of else ''}")
    db.commit()
    return run_deadline_alerts(db, as_of)


@router.get("/notifications", response_model=schemas.Page[schemas.NotificationOut])
def list_notifications(mine: bool = True, kind: str | None = None, skip: int = 0, limit: int = Query(100, le=1000),
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Notification)
    if mine or user.role != Role.admin:
        stmt = stmt.where(Notification.recipient_id == user.id)
    if kind:
        stmt = stmt.where(Notification.kind.like(f"{kind}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).offset(skip).limit(limit))
    items = []
    for n in rows:
        o = schemas.NotificationOut.model_validate(n)
        o.recipient_email = n.recipient.email
        items.append(o)
    return {"items": items, "total": total}


@router.post("/notifications/{notification_id}/read", status_code=204)
def mark_read(notification_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if n and n.recipient_id == user.id:
        n.is_read = True
        db.commit()
