"""Alertas automáticas de vencimiento (15, 10, 5, 3 y 1 día antes de la fecha límite).

Para cada actividad pendiente de cada inscripción activa se calcula el umbral aplicable
(el menor umbral >= días restantes). Así, si el proceso no corrió un día, se envía el
umbral correspondiente sin repetir los anteriores. La clave de deduplicación
"deadline:{actividad}:{destinatario}:{umbral}" impide reenviar la misma alerta.
"""
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Enrollment, EnrollmentStatus
from ..utils import utcnow
from .notifications import notify
from .progress import compute_progress, get_risk_settings

log = logging.getLogger(__name__)

ACTIVE = (EnrollmentStatus.enrolled, EnrollmentStatus.in_progress)


def applicable_threshold(days_left: int, thresholds: list[int]) -> int | None:
    if days_left < 0:
        return None
    candidates = [t for t in thresholds if days_left <= t]
    return min(candidates) if candidates else None


def run_deadline_alerts(db: Session, now: datetime | None = None) -> dict:
    now = now or utcnow()
    thresholds = get_settings().alert_days_list
    rs = get_risk_settings(db)
    sent_applicant = sent_tutor = skipped = 0
    enrollments = db.scalars(select(Enrollment).where(Enrollment.status.in_(ACTIVE))).all()
    for e in enrollments:
        prog = compute_progress(db, e, now, rs)
        for course in prog.courses:
            for a in course.activities:
                if a.status in ("approved", "submitted"):
                    continue
                t = applicable_threshold(a.days_left, thresholds)
                if t is None:
                    continue
                when = "mañana" if a.days_left <= 1 else f"en {a.days_left} días"
                subject = f"Recordatorio: '{a.title}' vence {when}"
                body = (f"Hola {e.applicant.full_name},\n\nLa actividad '{a.title}' del curso '{course.name}' "
                        f"vence el {a.due_date:%d/%m/%Y %H:%M} (UTC). Aún no registra una evidencia aprobada.\n"
                        f"Por favor carga tu evidencia en la plataforma.")
                n = notify(db, e.applicant, f"deadline_{t}", subject, body,
                           dedupe_key=f"deadline:{a.id}:{e.applicant_id}:{t}",
                           enrollment_id=e.id, applicant_id=e.applicant_id)
                if n:
                    sent_applicant += 1
                else:
                    skipped += 1
                if e.tutor:
                    nt = notify(db, e.tutor, f"tutor_deadline_{t}",
                                f"Postulante {e.applicant.full_name}: '{a.title}' vence {when}",
                                f"El postulante {e.applicant.full_name} tiene pendiente '{a.title}' "
                                f"({course.name}), con vencimiento el {a.due_date:%d/%m/%Y}. "
                                f"Nivel de riesgo actual: {prog.risk_level.value}.",
                                dedupe_key=f"deadline:{a.id}:{e.tutor_id}:{e.applicant_id}:{t}",
                                enrollment_id=e.id, applicant_id=e.applicant_id)
                    if nt:
                        sent_tutor += 1
    db.commit()
    result = {"run_at": now.isoformat(), "enrollments_checked": len(enrollments),
              "sent_to_applicants": sent_applicant, "sent_to_tutors": sent_tutor, "duplicates_skipped": skipped}
    log.info("Alertas de vencimiento: %s", result)
    return result
