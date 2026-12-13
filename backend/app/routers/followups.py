"""Registro de seguimientos de tutores y respuestas de postulantes."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import schemas
from ..access import can_review, get_enrollment_or_403, scope_enrollments
from ..audit import log_action
from ..database import get_db
from ..models import CaseStatus, ContactType, Enrollment, FollowUp, Role, User
from ..security import STAFF, get_current_user, require_roles
from ..serializers import followup_code, followup_out
from ..services.notifications import notify
from ..services.storage import get_storage
from ..utils import utcnow
from .evidences import read_validated_upload

router = APIRouter(prefix="/api", tags=["Seguimientos"])

RESULT_LABELS = {"contacted": "contactado", "no_answer": "sin respuesta", "rescheduled": "reprogramado",
                 "wrong_contact": "datos de contacto erróneos"}
CONTACT_LABELS = {"phone": "Llamada telefónica", "email": "Correo electrónico", "whatsapp": "WhatsApp",
                  "video": "Videoconferencia", "in_person": "Reunión presencial"}


def _get_followup(db: Session, user: User, followup_id: int) -> FollowUp:
    f = db.get(FollowUp, followup_id)
    if not f:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Seguimiento no encontrado")
    get_enrollment_or_403(db, user, f.enrollment_id)
    return f


@router.post("/enrollments/{enrollment_id}/followups", response_model=schemas.FollowUpOut, status_code=201)
def create_followup(enrollment_id: int, data: schemas.FollowUpIn, user: User = Depends(require_roles(*STAFF)),
                    db: Session = Depends(get_db)):
    e = get_enrollment_or_403(db, user, enrollment_id)
    if not can_review(user, e):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No está autorizado para registrar seguimientos")
    number = (db.scalar(select(func.max(FollowUp.number)).where(FollowUp.enrollment_id == e.id)) or 0) + 1
    f = FollowUp(enrollment_id=e.id, number=number, tutor_id=user.id,
                 **data.model_dump(exclude={"contact_at"}), contact_at=data.contact_at or utcnow())
    if data.applicant_response:
        f.response_at = utcnow()
    db.add(f)
    db.flush()
    code = followup_code(f)
    log_action(db, user, "followup_created", "followup", f.id,
               f"Seguimiento {code} por {CONTACT_LABELS[f.contact_type.value]}: {RESULT_LABELS[f.result.value]}"
               + (f". Compromisos: {f.commitments}" if f.commitments else ""),
               applicant_id=e.applicant_id, enrollment_id=e.id, data=data.model_dump(mode="json"))
    if f.contact_type == ContactType.email:
        notify(db, e.applicant, "followup_email", f"Seguimiento de tu curso preparatorio ({code})",
               f"Hola {e.applicant.full_name},\n\n{f.observations or ''}\n\n"
               + (f"Recomendaciones: {f.recommendations}\n" if f.recommendations else "")
               + (f"Compromisos: {f.commitments}\n" if f.commitments else "")
               + (f"Próxima acción: {f.next_action}\n" if f.next_action else "")
               + f"\nTu tutor: {user.full_name}. Puedes responder desde la plataforma.",
               dedupe_key=f"followup:{f.id}", enrollment_id=e.id, applicant_id=e.applicant_id)
    db.commit()
    return followup_out(f)


@router.get("/followups", response_model=list[schemas.FollowUpOut])
def list_followups(enrollment_id: int | None = None, tutor_id: int | None = None,
                   case_status: CaseStatus | None = None, unanswered: bool | None = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(FollowUp).where(FollowUp.enrollment_id.in_(scope_enrollments(select(Enrollment.id), user)))
    if enrollment_id:
        stmt = stmt.where(FollowUp.enrollment_id == enrollment_id)
    if tutor_id:
        stmt = stmt.where(FollowUp.tutor_id == tutor_id)
    if case_status:
        stmt = stmt.where(FollowUp.case_status == case_status)
    if unanswered is True:
        stmt = stmt.where(FollowUp.applicant_response.is_(None))
    return [followup_out(f) for f in db.scalars(stmt.order_by(FollowUp.contact_at.desc()))]


@router.patch("/followups/{followup_id}", response_model=schemas.FollowUpOut)
def update_followup(followup_id: int, data: schemas.FollowUpPatch, user: User = Depends(require_roles(*STAFF)),
                    db: Session = Depends(get_db)):
    f = _get_followup(db, user, followup_id)
    changes = data.model_dump(exclude_unset=True)
    before = {k: (getattr(f, k).value if hasattr(getattr(f, k), "value") else str(getattr(f, k))) for k in changes}
    for k, v in changes.items():
        setattr(f, k, v)
    if "applicant_response" in changes and changes["applicant_response"]:
        f.response_at = utcnow()
    log_action(db, user, "followup_updated", "followup", f.id, f"Actualizó el seguimiento {followup_code(f)}"
               + (f": estado del caso {before.get('case_status')} → {f.case_status.value}" if "case_status" in changes
                  else ""), applicant_id=f.enrollment.applicant_id, enrollment_id=f.enrollment_id,
               data={"before": before, "after": data.model_dump(mode="json", exclude_unset=True)})
    db.commit()
    return followup_out(f)


@router.post("/followups/{followup_id}/respond", response_model=schemas.FollowUpOut)
def respond_followup(followup_id: int, data: schemas.ApplicantResponseIn,
                     user: User = Depends(require_roles(Role.applicant)), db: Session = Depends(get_db)):
    """El postulante responde a un seguimiento desde la plataforma."""
    f = _get_followup(db, user, followup_id)
    f.applicant_response = data.applicant_response
    f.response_at = utcnow()
    if f.case_status == CaseStatus.open:
        f.case_status = CaseStatus.in_progress
    log_action(db, user, "followup_answered", "followup", f.id, f"Respondió al seguimiento {followup_code(f)}",
               applicant_id=user.id, enrollment_id=f.enrollment_id, data={"response": data.applicant_response})
    if f.tutor:
        notify(db, f.tutor, "followup_answered", f"{user.full_name} respondió el seguimiento {followup_code(f)}",
               f"Respuesta: {data.applicant_response}", dedupe_key=f"followup_answer:{f.id}:{f.response_at.isoformat()}",
               enrollment_id=f.enrollment_id, applicant_id=user.id)
    db.commit()
    return followup_out(f)


@router.post("/followups/{followup_id}/evidence", response_model=schemas.FollowUpOut)
async def attach_followup_evidence(followup_id: int, file: UploadFile = File(...),
                                   user: User = Depends(require_roles(*STAFF)), db: Session = Depends(get_db)):
    f = _get_followup(db, user, followup_id)
    data, ext, name = await read_validated_upload(file)
    f.evidence_file_key = get_storage().save(data, prefix=f"seguimientos/{f.enrollment_id}", extension=ext)
    f.evidence_filename = name
    log_action(db, user, "followup_evidence_attached", "followup", f.id,
               f"Adjuntó evidencia '{name}' al seguimiento {followup_code(f)}",
               applicant_id=f.enrollment.applicant_id, enrollment_id=f.enrollment_id)
    db.commit()
    return followup_out(f)


@router.get("/followups/{followup_id}/evidence")
def download_followup_evidence(followup_id: int, user: User = Depends(require_roles(*STAFF)),
                               db: Session = Depends(get_db)):
    f = _get_followup(db, user, followup_id)
    if not f.evidence_file_key:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El seguimiento no tiene evidencia adjunta")
    return StreamingResponse(get_storage().open(f.evidence_file_key), media_type="application/octet-stream",
                             headers={"Content-Disposition": f'attachment; filename="{f.evidence_filename}"',
                                      "Cache-Control": "no-store"})
