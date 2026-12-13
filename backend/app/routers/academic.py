"""Programas de maestría, convocatorias, cursos preparatorios y actividades."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import schemas
from ..access import ensure_manage_program, scope_programs
from ..audit import log_action
from ..database import get_db
from ..models import Activity, Call, CallStatus, Course, Program, Role, User
from ..security import MANAGERS, get_current_user, require_roles
from ..serializers import call_out, course_out, program_out

router = APIRouter(prefix="/api", tags=["Programas y cursos"])
Manager = Depends(require_roles(*MANAGERS))


def _get(db: Session, model, id_: int, label: str):
    obj = db.get(model, id_)
    if not obj:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label} no encontrado")
    return obj


def _dump(m) -> dict:
    return m.model_dump(mode="json")


# ---------------- Programas ----------------
@router.get("/programs", response_model=list[schemas.ProgramOut])
def list_programs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Postulantes y tutores ven los programas activos; coordinadores solo los suyos."""
    stmt = select(Program).order_by(Program.name)
    if user.role in (Role.applicant, Role.tutor):
        stmt = stmt.where(Program.is_active.is_(True))
    else:
        stmt = scope_programs(stmt, user)
    return [program_out(p) for p in db.scalars(stmt)]


@router.post("/programs", response_model=schemas.ProgramOut, status_code=201)
def create_program(data: schemas.ProgramIn, user: User = Manager, db: Session = Depends(get_db)):
    coord_id = data.coordinator_id if user.role == Role.admin else user.id
    if coord_id:
        c = db.get(User, coord_id)
        if not c or c.role != Role.coordinator:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "El coordinador indicado no es válido")
    p = Program(**data.model_dump(exclude={"coordinator_id"}), coordinator_id=coord_id)
    db.add(p)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un programa con ese código")
    log_action(db, user, "program_created", "program", p.id, f"Creó el programa {p.name}", data=_dump(data))
    db.commit()
    return program_out(p)


@router.put("/programs/{program_id}", response_model=schemas.ProgramOut)
def update_program(program_id: int, data: schemas.ProgramIn, user: User = Manager, db: Session = Depends(get_db)):
    p = _get(db, Program, program_id, "Programa")
    ensure_manage_program(user, p)
    for k, v in data.model_dump(exclude={"coordinator_id"}).items():
        setattr(p, k, v)
    if user.role == Role.admin:
        p.coordinator_id = data.coordinator_id
    log_action(db, user, "program_updated", "program", p.id, f"Actualizó el programa {p.name}", data=_dump(data))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un programa con ese código")
    return program_out(p)


# ---------------- Convocatorias ----------------
@router.get("/calls", response_model=list[schemas.CallOut])
def list_calls(program_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Call).join(Program).order_by(Call.start_date.desc())
    if program_id:
        stmt = stmt.where(Call.program_id == program_id)
    if user.role == Role.applicant:
        stmt = stmt.where(Call.status == CallStatus.open, Program.is_active.is_(True))
    elif user.role == Role.coordinator:
        stmt = stmt.where(Program.coordinator_id == user.id)
    return [call_out(c) for c in db.scalars(stmt)]


@router.post("/programs/{program_id}/calls", response_model=schemas.CallOut, status_code=201)
def create_call(program_id: int, data: schemas.CallIn, user: User = Manager, db: Session = Depends(get_db)):
    p = _get(db, Program, program_id, "Programa")
    ensure_manage_program(user, p)
    c = Call(program_id=p.id, **data.model_dump())
    db.add(c)
    db.flush()
    log_action(db, user, "call_created", "call", c.id, f"Creó la convocatoria {c.name} ({p.name})", data=_dump(data))
    db.commit()
    return call_out(c)


@router.put("/calls/{call_id}", response_model=schemas.CallOut)
def update_call(call_id: int, data: schemas.CallIn, user: User = Manager, db: Session = Depends(get_db)):
    c = _get(db, Call, call_id, "Convocatoria")
    ensure_manage_program(user, c.program)
    before = c.status.value
    for k, v in data.model_dump().items():
        setattr(c, k, v)
    log_action(db, user, "call_updated", "call", c.id, f"Actualizó la convocatoria {c.name}",
               data={**_dump(data), "previous_status": before})
    db.commit()
    return call_out(c)


# ---------------- Cursos ----------------
@router.get("/courses", response_model=list[schemas.CourseOut])
def list_courses(call_id: int | None = None, user: User = Manager, db: Session = Depends(get_db)):
    stmt = select(Course).join(Call).join(Program).order_by(Course.start_date)
    if call_id:
        stmt = stmt.where(Course.call_id == call_id)
    if user.role == Role.coordinator:
        stmt = stmt.where(Program.coordinator_id == user.id)
    return [course_out(c) for c in db.scalars(stmt)]


@router.get("/courses/{course_id}", response_model=schemas.CourseOut)
def get_course(course_id: int, user: User = Manager, db: Session = Depends(get_db)):
    c = _get(db, Course, course_id, "Curso")
    ensure_manage_program(user, c.call.program)
    return course_out(c)


@router.post("/courses", response_model=schemas.CourseOut, status_code=201)
def create_course(data: schemas.CourseIn, user: User = Manager, db: Session = Depends(get_db)):
    call = _get(db, Call, data.call_id, "Convocatoria")
    ensure_manage_program(user, call.program)
    c = Course(**data.model_dump())
    db.add(c)
    db.flush()
    log_action(db, user, "course_created", "course", c.id, f"Creó el curso {c.name} en {call.name}", data=_dump(data))
    db.commit()
    return course_out(c)


@router.put("/courses/{course_id}", response_model=schemas.CourseOut)
def update_course(course_id: int, data: schemas.CourseIn, user: User = Manager, db: Session = Depends(get_db)):
    c = _get(db, Course, course_id, "Curso")
    ensure_manage_program(user, c.call.program)
    target = _get(db, Call, data.call_id, "Convocatoria")
    ensure_manage_program(user, target.program)
    for k, v in data.model_dump().items():
        setattr(c, k, v)
    log_action(db, user, "course_updated", "course", c.id, f"Actualizó el curso {c.name}", data=_dump(data))
    db.commit()
    return course_out(c)


# ---------------- Actividades ----------------
def _check_weights(course: Course, new_weight: float, exclude_id: int | None = None) -> None:
    total = sum(a.weight for a in course.activities if a.id != exclude_id) + new_weight
    if total > 100.0001:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"La suma de ponderaciones del curso superaría 100% ({total:.1f}%)")


@router.post("/courses/{course_id}/activities", response_model=schemas.ActivityOut, status_code=201)
def create_activity(course_id: int, data: schemas.ActivityIn, user: User = Manager, db: Session = Depends(get_db)):
    c = _get(db, Course, course_id, "Curso")
    ensure_manage_program(user, c.call.program)
    _check_weights(c, data.weight)
    a = Activity(course_id=c.id, **data.model_dump())
    db.add(a)
    db.flush()
    log_action(db, user, "activity_created", "activity", a.id, f"Creó la actividad {a.title} en {c.name}",
               data=_dump(data))
    db.commit()
    return a


@router.put("/activities/{activity_id}", response_model=schemas.ActivityOut)
def update_activity(activity_id: int, data: schemas.ActivityIn, user: User = Manager, db: Session = Depends(get_db)):
    a = _get(db, Activity, activity_id, "Actividad")
    ensure_manage_program(user, a.course.call.program)
    _check_weights(a.course, data.weight, exclude_id=a.id)
    before = {"due_date": a.due_date.isoformat(), "weight": a.weight}
    for k, v in data.model_dump().items():
        setattr(a, k, v)
    log_action(db, user, "activity_updated", "activity", a.id, f"Actualizó la actividad {a.title}",
               data={"before": before, "after": _dump(data)})
    db.commit()
    return a


@router.delete("/activities/{activity_id}", status_code=204)
def delete_activity(activity_id: int, user: User = Manager, db: Session = Depends(get_db)):
    a = _get(db, Activity, activity_id, "Actividad")
    ensure_manage_program(user, a.course.call.program)
    from ..models import Evidence
    if db.scalar(select(Evidence.id).where(Evidence.activity_id == a.id).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "No se puede eliminar: la actividad ya tiene evidencias")
    log_action(db, user, "activity_deleted", "activity", a.id, f"Eliminó la actividad {a.title}")
    db.delete(a)
    db.commit()
