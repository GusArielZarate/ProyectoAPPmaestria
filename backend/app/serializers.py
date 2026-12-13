"""Conversión de entidades a esquemas de salida con datos derivados."""
from . import schemas
from .models import Call, Course, Enrollment, Evidence, FollowUp, Program
from .services.progress import EnrollmentProgress


def program_out(p: Program) -> schemas.ProgramOut:
    out = schemas.ProgramOut.model_validate(p)
    out.coordinator_name = p.coordinator.full_name if p.coordinator else None
    return out


def call_out(c: Call) -> schemas.CallOut:
    out = schemas.CallOut.model_validate(c)
    out.program_name = c.program.name
    out.enrolled_count = len(c.enrollments)
    return out


def course_out(c: Course) -> schemas.CourseOut:
    out = schemas.CourseOut.model_validate(c)
    out.call_name = c.call.name
    out.program_id = c.call.program_id
    out.program_name = c.call.program.name
    out.total_weight = round(sum(a.weight for a in c.activities), 2)
    return out


def evidence_out(ev: Evidence) -> schemas.EvidenceOut:
    out = schemas.EvidenceOut.model_validate(ev)
    out.activity_title = ev.activity.title
    out.course_name = ev.activity.course.name
    out.applicant_name = ev.enrollment.applicant.full_name
    out.reviewer_name = ev.reviewer.full_name if ev.reviewer else None
    return out


def followup_code(f: FollowUp) -> str:
    return f"SEG-{f.enrollment_id:04d}-{f.number:03d}"


def followup_out(f: FollowUp) -> schemas.FollowUpOut:
    out = schemas.FollowUpOut.model_validate(f)
    out.code = followup_code(f)
    out.tutor_name = f.tutor.full_name if f.tutor else None
    out.applicant_name = f.enrollment.applicant.full_name
    return out


def enrollment_summary(e: Enrollment, p: EnrollmentProgress) -> schemas.EnrollmentSummary:
    return schemas.EnrollmentSummary(
        id=e.id, applicant_id=e.applicant_id, applicant_name=e.applicant.full_name,
        applicant_email=e.applicant.email, program_id=e.call.program_id, program_name=e.call.program.name,
        call_id=e.call_id, call_name=e.call.name, tutor_id=e.tutor_id,
        tutor_name=e.tutor.full_name if e.tutor else None, status=e.status, enrolled_at=e.enrolled_at,
        progress_pct=p.progress_pct, days_remaining=p.days_remaining, pending=p.pending, overdue=p.overdue,
        followups=len(e.followups), risk_level=p.risk_level.value, risk_reasons=p.risk_reasons)
