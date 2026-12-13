from sqlalchemy.orm import Session

from ..audit import log_action
from ..models import Enrollment, EnrollmentStatus, User
from ..utils import utcnow
from .notifications import notify
from .progress import compute_progress

LABELS = {"enrolled": "Inscrito", "in_progress": "En curso", "approved": "Aprobado", "failed": "No aprobado",
          "withdrawn": "Retirado"}


def change_status(db: Session, e: Enrollment, new: EnrollmentStatus, actor: User | None, reason: str | None = None):
    if e.status == new:
        return
    old = e.status
    e.status = new
    e.status_changed_at = utcnow()
    log_action(db, actor, "enrollment_status_changed", "enrollment", e.id,
               f"Estado de la inscripción: {LABELS[old.value]} → {LABELS[new.value]}"
               + (f". Motivo: {reason}" if reason else ""),
               applicant_id=e.applicant_id, enrollment_id=e.id,
               data={"from": old.value, "to": new.value, "reason": reason})
    db.flush()
    notify(db, e.applicant, "enrollment_status", f"Tu estado cambió a: {LABELS[new.value]}",
           f"Hola {e.applicant.full_name},\n\nEl estado de tu inscripción en {e.call.program.name} "
           f"({e.call.name}) cambió a: {LABELS[new.value]}." + (f"\nMotivo: {reason}" if reason else ""),
           dedupe_key=f"status:{e.id}:{new.value}:{e.status_changed_at.isoformat()}",
           enrollment_id=e.id, applicant_id=e.applicant_id)


def refresh_status(db: Session, e: Enrollment, actor: User | None) -> None:
    """Actualiza automáticamente el estado según las evidencias registradas."""
    if e.status in (EnrollmentStatus.withdrawn, EnrollmentStatus.failed, EnrollmentStatus.approved):
        return
    db.flush()
    db.refresh(e)
    p = compute_progress(db, e)
    if p.meets_requirements:
        change_status(db, e, EnrollmentStatus.approved, actor, "Cumplió todos los requisitos de aprobación")
    elif e.status == EnrollmentStatus.enrolled and e.evidences:
        change_status(db, e, EnrollmentStatus.in_progress, actor, "Primera evidencia registrada")
