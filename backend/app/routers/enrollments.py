"""Inscripciones, avance individual e historial de trazabilidad."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import schemas
from ..access import can_manage_program, get_enrollment_or_403, scope_enrollments
from ..audit import log_action
from ..database import get_db
from ..models import AuditLog, Call, CallStatus, Enrollment, EnrollmentStatus, Program, Role, User
from ..security import MANAGERS, get_current_user, require_roles
from ..serializers import enrollment_summary, followup_out, evidence_out
from ..services.enrollment_status import change_status
from ..services.notifications import notify
from ..services.progress import compute_progress, get_risk_settings

router = APIRouter(prefix="/api/enrollments", tags=["Inscripciones y seguimiento individual"])


def list_scoped(db: Session, user: User, *, program_id=None, call_id=None, tutor_id=None, status_=None,
                risk=None, q=None) -> list[schemas.EnrollmentSummary]:
    stmt = scope_enrollments(select(Enrollment).join(Call).join(User, Enrollment.applicant_id == User.id), user)
    if program_id:
        stmt = stmt.where(Call.program_id == program_id)
    if call_id:
        stmt = stmt.where(Enrollment.call_id == call_id)
    if tutor_id:
        stmt = stmt.where(Enrollment.tutor_id == tutor_id)
    if status_:
        stmt = stmt.where(Enrollment.status == status_)
    if q:
        stmt = stmt.where(or_(User.full_name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    rs = get_risk_settings(db)
    out = []
    for e in db.scalars(stmt.order_by(User.full_name)):
        s = enrollment_summary(e, compute_progress(db, e, rs=rs))
        if not risk or s.risk_level == risk:
            out.append(s)
    return out


@router.get("", response_model=list[schemas.EnrollmentSummary])
def list_enrollments(program_id: int | None = None, call_id: int | None = None, tutor_id: int | None = None,
                     status_: EnrollmentStatus | None = Query(None, alias="status"),
                     risk: str | None = Query(None, pattern="^(low|medium|high)$"), q: str | None = None,
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list_scoped(db, user, program_id=program_id, call_id=call_id, tutor_id=tutor_id, status_=status_,
                       risk=risk, q=q)


@router.post("", response_model=schemas.EnrollmentSummary, status_code=201)
def enroll(data: schemas.EnrollIn, user: User = Depends(require_roles(Role.applicant)),
           db: Session = Depends(get_db)):
    """El postulante selecciona el programa (convocatoria abierta) y queda inscrito en sus cursos."""
    call = db.get(Call, data.call_id)
    if not call or call.status != CallStatus.open or not call.program.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La convocatoria no está abierta para inscripciones")
    if db.scalar(select(Enrollment).where(Enrollment.applicant_id == user.id, Enrollment.call_id == call.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya está inscrito en esta convocatoria")
    active = db.scalar(select(Enrollment).join(Call).where(
        Enrollment.applicant_id == user.id, Call.program_id == call.program_id,
        Enrollment.status.in_([EnrollmentStatus.enrolled, EnrollmentStatus.in_progress])))
    if active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya tiene una inscripción activa en este programa")
    e = Enrollment(applicant_id=user.id, call_id=call.id)
    db.add(e)
    db.flush()
    db.refresh(e)
    log_action(db, user, "enrollment_created", "enrollment", e.id,
               f"Inscripción en {call.program.name} - {call.name}", applicant_id=user.id, enrollment_id=e.id)
    courses = ", ".join(c.name for c in call.courses) or "por asignar"
    notify(db, user, "enrollment", f"Inscripción confirmada: {call.program.name}",
           f"Hola {user.full_name},\n\nTu inscripción en {call.program.name} ({call.name}) fue registrada.\n"
           f"Cursos preparatorios asignados: {courses}.", dedupe_key=f"enrollment:{e.id}:applicant",
           enrollment_id=e.id, applicant_id=user.id)
    if call.program.coordinator:
        notify(db, call.program.coordinator, "enrollment_coordinator", f"Nueva inscripción: {user.full_name}",
               f"{user.full_name} ({user.email}) se inscribió en {call.program.name} - {call.name}. "
               f"Recuerde asignarle un tutor.", dedupe_key=f"enrollment:{e.id}:coordinator",
               enrollment_id=e.id, applicant_id=user.id)
    db.commit()
    return enrollment_summary(e, compute_progress(db, e))


@router.get("/{enrollment_id}")
def enrollment_detail(enrollment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Vista de seguimiento individual: datos, cursos, actividades, avance, plazos y riesgo."""
    e = get_enrollment_or_403(db, user, enrollment_id)
    p = compute_progress(db, e)
    a = e.applicant
    return {
        "summary": enrollment_summary(e, p),
        "applicant": {"id": a.id, "full_name": a.full_name, "email": a.email, "phone": a.phone,
                      "last_login_at": a.last_login_at,
                      "profile": schemas.ProfileOut.model_validate(a.profile) if a.profile else None},
        "call": {"id": e.call.id, "name": e.call.name, "start_date": e.call.start_date, "end_date": e.call.end_date,
                 "min_completion_pct": e.call.min_completion_pct, "requirements": e.call.requirements},
        "progress": p.to_dict(),
        "evidences": [evidence_out(x) for x in sorted(e.evidences, key=lambda x: x.uploaded_at, reverse=True)],
        "followups": [followup_out(f) for f in sorted(e.followups, key=lambda f: f.number, reverse=True)],
        "can_manage": user.role != Role.applicant and (user.role != Role.coordinator
                                                      or can_manage_program(user, e.call.program)),
    }


@router.patch("/{enrollment_id}", response_model=schemas.EnrollmentSummary)
def update_enrollment(enrollment_id: int, data: schemas.EnrollmentPatch, user: User = Depends(require_roles(*MANAGERS)),
                      db: Session = Depends(get_db)):
    e = get_enrollment_or_403(db, user, enrollment_id)
    changes = data.model_dump(exclude_unset=True)
    if "tutor_id" in changes and changes["tutor_id"] != e.tutor_id:
        tutor = db.get(User, changes["tutor_id"]) if changes["tutor_id"] else None
        if changes["tutor_id"] and (not tutor or tutor.role != Role.tutor or not tutor.is_active):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "El tutor indicado no es válido")
        old = e.tutor.full_name if e.tutor else "sin tutor"
        e.tutor_id = tutor.id if tutor else None
        log_action(db, user, "tutor_assigned", "enrollment", e.id,
                   f"Tutor asignado: {old} → {tutor.full_name if tutor else 'sin tutor'}",
                   applicant_id=e.applicant_id, enrollment_id=e.id, data={"tutor_id": e.tutor_id})
        if tutor:
            db.flush()
            notify(db, tutor, "tutor_assignment", f"Nuevo postulante asignado: {e.applicant.full_name}",
                   f"Se le asignó el seguimiento de {e.applicant.full_name} en {e.call.program.name}.",
                   dedupe_key=f"tutor_assign:{e.id}:{tutor.id}", enrollment_id=e.id, applicant_id=e.applicant_id)
    if changes.get("status"):
        change_status(db, e, changes["status"], user, data.reason)
    db.commit()
    db.refresh(e)
    return enrollment_summary(e, compute_progress(db, e))


@router.get("/{enrollment_id}/history", response_model=list[schemas.AuditOut])
def enrollment_history(enrollment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Historial cronológico de todas las acciones sobre el postulante en esta inscripción."""
    e = get_enrollment_or_403(db, user, enrollment_id)
    stmt = select(AuditLog).where(or_(AuditLog.enrollment_id == e.id,
                                      (AuditLog.applicant_id == e.applicant_id) & AuditLog.enrollment_id.is_(None)))
    if user.role == Role.applicant:
        stmt = stmt.where(AuditLog.action.notin_(["login_failed"]))
    return db.scalars(stmt.order_by(AuditLog.timestamp, AuditLog.id)).all()
