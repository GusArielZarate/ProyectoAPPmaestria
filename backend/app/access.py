"""Reglas de alcance de datos por rol (qué registros puede ver cada usuario)."""
from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from .models import Call, Enrollment, Program, Role, User


def scope_enrollments(stmt: Select, user: User) -> Select:
    """Filtra una consulta sobre Enrollment según el rol del usuario."""
    if user.role == Role.admin:
        return stmt
    if user.role == Role.coordinator:
        return stmt.where(Enrollment.call_id.in_(
            select(Call.id).join(Program).where(Program.coordinator_id == user.id)))
    if user.role == Role.tutor:
        return stmt.where(Enrollment.tutor_id == user.id)
    return stmt.where(Enrollment.applicant_id == user.id)


def scope_programs(stmt: Select, user: User) -> Select:
    if user.role == Role.coordinator:
        return stmt.where(Program.coordinator_id == user.id)
    return stmt


def can_manage_program(user: User, program: Program) -> bool:
    return user.role == Role.admin or (user.role == Role.coordinator and program.coordinator_id == user.id)


def ensure_manage_program(user: User, program: Program) -> None:
    if not can_manage_program(user, program):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No gestiona este programa")


def can_view_enrollment(user: User, e: Enrollment) -> bool:
    if user.role == Role.admin:
        return True
    if user.role == Role.coordinator:
        return e.call.program.coordinator_id == user.id
    if user.role == Role.tutor:
        return e.tutor_id == user.id
    return e.applicant_id == user.id


def get_enrollment_or_403(db: Session, user: User, enrollment_id: int) -> Enrollment:
    e = db.get(Enrollment, enrollment_id)
    if not e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Inscripción no encontrada")
    if not can_view_enrollment(user, e):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No tiene acceso a esta inscripción")
    return e


def can_review(user: User, e: Enrollment) -> bool:
    """Coordinador del programa, tutor asignado o administrador pueden revisar evidencias."""
    return user.role != Role.applicant and can_view_enrollment(user, e)
