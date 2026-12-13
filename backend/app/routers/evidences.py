"""Carga, descarga protegida y revisión de evidencias."""
import mimetypes
from pathlib import PurePath

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas
from ..access import can_review, get_enrollment_or_403, scope_enrollments
from ..audit import log_action
from ..config import get_settings
from ..database import get_db
from ..models import Activity, Enrollment, EnrollmentStatus, Evidence, EvidenceStatus, Role, User
from ..security import STAFF, get_current_user, require_roles
from ..serializers import evidence_out
from ..services.enrollment_status import refresh_status
from ..services.notifications import notify
from ..services.storage import get_storage, sha256_of
from ..utils import utcnow

router = APIRouter(prefix="/api", tags=["Evidencias"])

MAGIC = {"pdf": [b"%PDF"], "png": [b"\x89PNG"], "jpg": [b"\xff\xd8\xff"], "jpeg": [b"\xff\xd8\xff"],
         "zip": [b"PK"], "docx": [b"PK"], "xlsx": [b"PK"], "pptx": [b"PK"],
         "doc": [b"\xd0\xcf\x11\xe0"], "xls": [b"\xd0\xcf\x11\xe0"], "ppt": [b"\xd0\xcf\x11\xe0"]}


async def read_validated_upload(file: UploadFile) -> tuple[bytes, str, str]:
    """Valida extensión, tamaño y firma del archivo. Devuelve (bytes, extensión, nombre seguro)."""
    s = get_settings()
    name = PurePath(file.filename or "archivo").name[:200]
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in s.allowed_extension_set:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Tipo de archivo no permitido. Permitidos: {', '.join(sorted(s.allowed_extension_set))}")
    data = await file.read(s.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"El archivo supera {s.max_upload_mb} MB")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El archivo está vacío")
    if ext in MAGIC and not any(data.startswith(m) for m in MAGIC[ext]):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El contenido del archivo no corresponde a su extensión")
    return data, ext, name


@router.post("/enrollments/{enrollment_id}/evidences", response_model=schemas.EvidenceOut, status_code=201)
async def upload_evidence(enrollment_id: int, activity_id: int = Form(...), comment: str | None = Form(None),
                          file: UploadFile = File(...), user: User = Depends(require_roles(Role.applicant)),
                          db: Session = Depends(get_db)):
    e = get_enrollment_or_403(db, user, enrollment_id)
    if e.status not in (EnrollmentStatus.enrolled, EnrollmentStatus.in_progress):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La inscripción no está activa")
    activity = db.get(Activity, activity_id)
    if not activity or activity.course.call_id != e.call_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La actividad no pertenece a sus cursos asignados")
    prior = [x for x in e.evidences if x.activity_id == activity_id]
    if any(x.status == EvidenceStatus.approved for x in prior):
        raise HTTPException(status.HTTP_409_CONFLICT, "La actividad ya tiene una evidencia aprobada")
    if any(x.status == EvidenceStatus.pending for x in prior):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya hay una evidencia en revisión para esta actividad")
    data, ext, name = await read_validated_upload(file)
    key = get_storage().save(data, prefix=f"evidencias/{e.applicant_id}/{e.id}/{activity_id}", extension=ext)
    ev = Evidence(enrollment_id=e.id, activity_id=activity_id, file_key=key, original_filename=name,
                  content_type=mimetypes.guess_type(name)[0] or "application/octet-stream", size_bytes=len(data),
                  sha256=sha256_of(data), applicant_comment=(comment or "").strip()[:2000] or None)
    db.add(ev)
    db.flush()
    late = " (fuera de plazo)" if ev.uploaded_at > activity.due_date else ""
    log_action(db, user, "evidence_uploaded", "evidence", ev.id,
               f"Cargó la evidencia '{name}' para '{activity.title}'{late}",
               applicant_id=e.applicant_id, enrollment_id=e.id,
               data={"activity_id": activity_id, "sha256": ev.sha256, "size": ev.size_bytes, "late": bool(late)})
    notify(db, user, "evidence_uploaded", f"Evidencia recibida: {activity.title}",
           f"Hola {user.full_name},\n\nRecibimos tu evidencia '{name}' para la actividad '{activity.title}' "
           f"el {ev.uploaded_at:%d/%m/%Y %H:%M} (UTC). Será revisada por tu tutor o coordinador.",
           dedupe_key=f"evidence_uploaded:{ev.id}:applicant", enrollment_id=e.id, applicant_id=e.applicant_id)
    for reviewer in {r for r in (e.tutor, e.call.program.coordinator) if r}:
        notify(db, reviewer, "evidence_to_review", f"Evidencia por revisar: {user.full_name}",
               f"{user.full_name} cargó '{name}' para '{activity.title}'. Revísela en la plataforma.",
               dedupe_key=f"evidence_uploaded:{ev.id}:{reviewer.id}", enrollment_id=e.id, applicant_id=e.applicant_id)
    refresh_status(db, e, user)
    db.commit()
    return evidence_out(ev)


@router.get("/evidences", response_model=list[schemas.EvidenceOut])
def list_evidences(status_: EvidenceStatus | None = Query(None, alias="status"), enrollment_id: int | None = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Bandeja de evidencias según permisos (para revisores: las de sus postulantes)."""
    stmt = select(Evidence).join(Enrollment).where(Enrollment.id.in_(
        scope_enrollments(select(Enrollment.id), user)))
    if status_:
        stmt = stmt.where(Evidence.status == status_)
    if enrollment_id:
        stmt = stmt.where(Evidence.enrollment_id == enrollment_id)
    return [evidence_out(x) for x in db.scalars(stmt.order_by(Evidence.uploaded_at.desc()))]


@router.get("/evidences/{evidence_id}/download")
def download_evidence(evidence_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Descarga autenticada: el archivo nunca está expuesto públicamente."""
    ev = db.get(Evidence, evidence_id)
    if not ev:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evidencia no encontrada")
    get_enrollment_or_403(db, user, ev.enrollment_id)
    log_action(db, user, "evidence_downloaded", "evidence", ev.id, f"Descargó la evidencia '{ev.original_filename}'",
               applicant_id=ev.enrollment.applicant_id, enrollment_id=ev.enrollment_id)
    db.commit()
    return StreamingResponse(get_storage().open(ev.file_key), media_type=ev.content_type, headers={
        "Content-Disposition": f'attachment; filename="{ev.original_filename.replace(chr(34), "")}"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/evidences/{evidence_id}/review", response_model=schemas.EvidenceOut)
def review_evidence(evidence_id: int, data: schemas.EvidenceReview, user: User = Depends(require_roles(*STAFF)),
                    db: Session = Depends(get_db)):
    ev = db.get(Evidence, evidence_id)
    if not ev:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evidencia no encontrada")
    e = ev.enrollment
    if not can_review(user, e):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No está autorizado para revisar esta evidencia")
    if ev.status != EvidenceStatus.pending:
        raise HTTPException(status.HTTP_409_CONFLICT, "La evidencia ya fue revisada")
    ev.status = data.status
    ev.observations = data.observations
    ev.score = data.score if data.status == EvidenceStatus.approved else None
    ev.reviewer_id = user.id
    ev.reviewed_at = utcnow()
    verb = "Aprobó" if data.status == EvidenceStatus.approved else "Rechazó"
    log_action(db, user, f"evidence_{data.status.value}", "evidence", ev.id,
               f"{verb} la evidencia '{ev.original_filename}' de '{ev.activity.title}'"
               + (f". Observaciones: {data.observations}" if data.observations else ""),
               applicant_id=e.applicant_id, enrollment_id=e.id,
               data={"status": data.status.value, "score": ev.score, "observations": data.observations})
    estado = "aprobada" if data.status == EvidenceStatus.approved else "rechazada"
    notify(db, e.applicant, f"evidence_{data.status.value}", f"Tu evidencia fue {estado}: {ev.activity.title}",
           f"Hola {e.applicant.full_name},\n\nTu evidencia '{ev.original_filename}' para '{ev.activity.title}' "
           f"fue {estado} por {user.full_name}."
           + (f"\nCalificación: {ev.score}" if ev.score is not None else "")
           + (f"\nObservaciones: {data.observations}" if data.observations else "")
           + ("\nPor favor corrige y vuelve a cargarla." if data.status == EvidenceStatus.rejected else ""),
           dedupe_key=f"evidence_review:{ev.id}", enrollment_id=e.id, applicant_id=e.applicant_id)
    refresh_status(db, e, user)
    db.commit()
    return evidence_out(ev)
