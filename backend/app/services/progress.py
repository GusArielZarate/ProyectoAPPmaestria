"""Cálculo de avance, cumplimiento y nivel de riesgo a partir de los datos almacenados.

Reglas (documentadas también en docs/ARQUITECTURA.md):

Estado de una actividad para una inscripción (según su última evidencia):
  approved       -> tiene al menos una evidencia aprobada (cuenta como completada)
  submitted      -> última evidencia en revisión
  rejected       -> última evidencia rechazada (debe volver a cargar)
  not_submitted  -> sin evidencias

Avance de un curso  = suma de ponderaciones de actividades aprobadas / suma total de ponderaciones * 100
Avance general      = promedio del avance de los cursos de la convocatoria
Nota de un curso    = sum(ponderación * nota) / sum(ponderación)   (nota = 100 si se aprueba sin calificación)
Curso aprobado      = todas las actividades obligatorias aprobadas y nota >= nota mínima del curso
Postulante aprobado = todos los cursos aprobados y avance >= % mínimo de la convocatoria

Semáforo de riesgo (umbrales configurables en la tabla risk_settings):
  ALTO  si: actividades vencidas sin entregar >= overdue_activities_high
         o: días sin actividad >= inactivity_days_high
         o: seguimientos consecutivos sin respuesta >= unanswered_followups_high
  MEDIO si: alguna actividad pendiente vence en <= deadline_near_days_medium días
         o: avance esperado (tiempo transcurrido) - avance real >= progress_gap_medium
         o: avance < low_progress_pct_medium habiendo transcurrido >= 50% de la convocatoria
         o: evidencias rechazadas pendientes de corrección >= rejected_evidences_medium
  BAJO  en otro caso (avance adecuado y cumplimiento dentro de plazos).
"""
from dataclasses import asdict, dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import (ContactResult, Enrollment, EnrollmentStatus, EvidenceStatus, RiskLevel, RiskSettings)
from ..utils import utcnow


@dataclass
class ActivityProgress:
    id: int
    course_id: int
    title: str
    type: str
    weight: float
    due_date: datetime
    is_mandatory: bool
    status: str
    score: float | None
    days_left: int
    overdue: bool
    compliance: str  # on_time | late | overdue | upcoming
    last_evidence_id: int | None


@dataclass
class CourseProgress:
    id: int
    name: str
    passing_score: float
    progress_pct: float
    grade: float
    passed: bool
    activities: list[ActivityProgress] = field(default_factory=list)


@dataclass
class EnrollmentProgress:
    enrollment_id: int
    progress_pct: float
    expected_pct: float
    completed: int
    pending: int
    overdue: int
    rejected_pending: int
    total: int
    days_remaining: int | None
    next_due_date: datetime | None
    last_activity_at: datetime
    inactivity_days: int
    unanswered_followups: int
    meets_requirements: bool
    risk_level: RiskLevel
    risk_reasons: list[str]
    courses: list[CourseProgress]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["risk_level"] = self.risk_level.value
        return d


def get_risk_settings(db: Session) -> RiskSettings:
    rs = db.get(RiskSettings, 1)
    if rs is None:
        rs = RiskSettings(id=1)
        db.add(rs)
        db.flush()
    return rs


def _days_between(a: datetime, b: datetime) -> int:
    return (a.date() - b.date()).days


def compute_progress(db: Session, e: Enrollment, now: datetime | None = None,
                     rs: RiskSettings | None = None) -> EnrollmentProgress:
    now = now or utcnow()
    rs = rs or get_risk_settings(db)

    by_activity: dict[int, list] = {}
    for ev in sorted(e.evidences, key=lambda x: x.uploaded_at):
        by_activity.setdefault(ev.activity_id, []).append(ev)

    courses: list[CourseProgress] = []
    completed = pending = overdue = rejected_pending = total = 0
    next_due: datetime | None = None
    for c in sorted(e.call.courses, key=lambda c: c.start_date):
        if not c.is_active:
            continue
        acts: list[ActivityProgress] = []
        w_total = w_done = w_score = 0.0
        mandatory_ok = True
        for a in c.activities:
            evs = by_activity.get(a.id, [])
            approved = [x for x in evs if x.status == EvidenceStatus.approved]
            last = evs[-1] if evs else None
            if approved:
                status = "approved"
                score = approved[-1].score if approved[-1].score is not None else 100.0
            elif last is not None:
                status = "submitted" if last.status == EvidenceStatus.pending else "rejected"
                score = None
            else:
                status, score = "not_submitted", None
            days_left = _days_between(a.due_date, now)
            is_overdue = status in ("not_submitted", "rejected") and a.due_date < now
            if evs:
                compliance = "on_time" if evs[0].uploaded_at <= a.due_date else "late"
            else:
                compliance = "overdue" if a.due_date < now else "upcoming"
            w_total += a.weight
            total += 1
            if status == "approved":
                completed += 1
                w_done += a.weight
                w_score += a.weight * (score or 0)
            else:
                pending += 1
                if a.is_mandatory:
                    mandatory_ok = False
                if is_overdue:
                    overdue += 1
                if status == "rejected":
                    rejected_pending += 1
                if a.due_date >= now and status != "submitted" and (next_due is None or a.due_date < next_due):
                    next_due = a.due_date
            acts.append(ActivityProgress(a.id, c.id, a.title, a.type.value, a.weight, a.due_date, a.is_mandatory,
                                         status, score, days_left, is_overdue, compliance,
                                         last.id if last else None))
        progress = round(w_done / w_total * 100, 2) if w_total else 0.0
        grade = round(w_score / w_total, 2) if w_total else 0.0
        courses.append(CourseProgress(c.id, c.name, c.passing_score, progress, grade,
                                      bool(acts) and mandatory_ok and grade >= c.passing_score, acts))

    progress_pct = round(sum(c.progress_pct for c in courses) / len(courses), 2) if courses else 0.0
    meets = bool(courses) and all(c.passed for c in courses) and progress_pct >= e.call.min_completion_pct

    span = (e.call.end_date - e.call.start_date).days or 1
    elapsed = min(max((now.date() - e.call.start_date).days / span, 0.0), 1.0)
    expected_pct = round(elapsed * 100, 2)

    moments = [e.enrolled_at] + [x.uploaded_at for x in e.evidences]
    moments += [f.response_at for f in e.followups if f.response_at]
    if e.applicant.last_login_at:
        moments.append(e.applicant.last_login_at)
    last_activity = max(moments)
    inactivity = max(_days_between(now, last_activity), 0)

    unanswered = 0
    for f in sorted(e.followups, key=lambda f: f.contact_at, reverse=True):
        if f.applicant_response or f.result == ContactResult.contacted:
            break
        unanswered += 1

    reasons_high, reasons_med = [], []
    if overdue >= rs.overdue_activities_high:
        reasons_high.append(f"{overdue} actividad(es) vencida(s) sin entregar")
    if inactivity >= rs.inactivity_days_high:
        reasons_high.append(f"{inactivity} días sin actividad")
    if unanswered >= rs.unanswered_followups_high:
        reasons_high.append(f"{unanswered} seguimiento(s) consecutivo(s) sin respuesta")
    if next_due is not None and _days_between(next_due, now) <= rs.deadline_near_days_medium:
        reasons_med.append(f"Fecha límite próxima ({_days_between(next_due, now)} días)")
    if expected_pct - progress_pct >= rs.progress_gap_medium:
        reasons_med.append(f"Avance {progress_pct}% por debajo del esperado {expected_pct}%")
    if elapsed >= 0.5 and progress_pct < rs.low_progress_pct_medium:
        reasons_med.append(f"Bajo porcentaje de avance ({progress_pct}%)")
    if rejected_pending >= rs.rejected_evidences_medium:
        reasons_med.append(f"{rejected_pending} evidencia(s) rechazada(s) por corregir")

    if e.status in (EnrollmentStatus.approved, EnrollmentStatus.withdrawn, EnrollmentStatus.failed):
        level, reasons = RiskLevel.low, [f"Inscripción finalizada ({e.status.value})"]
        if e.status == EnrollmentStatus.failed:
            level = RiskLevel.high
    elif reasons_high:
        level, reasons = RiskLevel.high, reasons_high + reasons_med
    elif reasons_med:
        level, reasons = RiskLevel.medium, reasons_med
    else:
        level, reasons = RiskLevel.low, ["Avance adecuado y entregas dentro de plazo"]

    return EnrollmentProgress(
        enrollment_id=e.id, progress_pct=progress_pct, expected_pct=expected_pct, completed=completed,
        pending=pending, overdue=overdue, rejected_pending=rejected_pending, total=total,
        days_remaining=_days_between(next_due, now) if next_due else None, next_due_date=next_due,
        last_activity_at=last_activity, inactivity_days=inactivity, unanswered_followups=unanswered,
        meets_requirements=meets, risk_level=level, risk_reasons=reasons, courses=courses)
