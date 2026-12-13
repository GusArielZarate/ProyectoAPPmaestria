"""Dashboard ejecutivo: indicadores calculados en vivo a partir de los datos almacenados."""
from collections import Counter, defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..access import scope_enrollments
from ..database import get_db
from ..models import Call, ContactResult, Course, Enrollment, EnrollmentStatus, Program, Role, User
from ..security import get_current_user
from ..services.progress import compute_progress, get_risk_settings
from ..utils import today, utcnow

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def build_dashboard(db: Session, user: User, program_id: int | None = None) -> dict:
    stmt = scope_enrollments(select(Enrollment).join(Call), user)
    if program_id:
        stmt = stmt.where(Call.program_id == program_id)
    enrollments = db.scalars(stmt).all()
    rs = get_risk_settings(db)
    now = utcnow()

    risk = Counter({"low": 0, "medium": 0, "high": 0})
    status = Counter()
    by_program = Counter()
    buckets = Counter({"0-25%": 0, "25-50%": 0, "50-75%": 0, "75-100%": 0})
    acts = Counter({"completed": 0, "pending": 0, "overdue": 0})
    compliance = Counter({"on_time": 0, "late": 0, "overdue": 0, "upcoming": 0})
    by_tutor: dict[str, Counter] = defaultdict(Counter)
    progress_sum = 0.0
    followups_total = unanswered = 0
    at_risk = []
    call_ids = set()

    for e in enrollments:
        p = compute_progress(db, e, now, rs)
        call_ids.add(e.call_id)
        risk[p.risk_level.value] += 1
        status[e.status.value] += 1
        by_program[e.call.program.name] += 1
        progress_sum += p.progress_pct
        b = "0-25%" if p.progress_pct < 25 else "25-50%" if p.progress_pct < 50 else \
            "50-75%" if p.progress_pct < 75 else "75-100%"
        buckets[b] += 1
        acts["completed"] += p.completed
        acts["pending"] += p.pending - p.overdue
        acts["overdue"] += p.overdue
        for c in p.courses:
            for a in c.activities:
                compliance[a.compliance] += 1
        for f in e.followups:
            followups_total += 1
            name = f.tutor.full_name if f.tutor else "Sin tutor"
            by_tutor[name]["total"] += 1
            if not f.applicant_response and f.result != ContactResult.contacted:
                unanswered += 1
                by_tutor[name]["unanswered"] += 1
        if p.risk_level.value != "low":
            at_risk.append({"enrollment_id": e.id, "applicant_name": e.applicant.full_name,
                            "program_name": e.call.program.name, "tutor_name": e.tutor.full_name if e.tutor else None,
                            "progress_pct": p.progress_pct, "risk_level": p.risk_level.value,
                            "risk_reasons": p.risk_reasons, "days_remaining": p.days_remaining})

    courses_stmt = select(Course).join(Call).join(Program).where(Course.is_active.is_(True),
                                                                 Course.end_date >= today())
    if user.role == Role.coordinator:
        courses_stmt = courses_stmt.where(Program.coordinator_id == user.id)
    elif user.role in (Role.tutor, Role.applicant):
        courses_stmt = courses_stmt.where(Course.call_id.in_(call_ids or {-1}))
    if program_id:
        courses_stmt = courses_stmt.where(Call.program_id == program_id)
    active_courses = len(db.scalars(courses_stmt).all())

    due = compliance["on_time"] + compliance["late"] + compliance["overdue"]
    n = len(enrollments)
    at_risk.sort(key=lambda r: (r["risk_level"] != "high", r["progress_pct"]))
    return {
        "generated_at": now,
        "kpis": {
            "total_applicants": len({e.applicant_id for e in enrollments}),
            "total_enrollments": n,
            "active_courses": active_courses,
            "approved_applicants": status.get(EnrollmentStatus.approved.value, 0),
            "at_risk_applicants": risk["high"] + risk["medium"],
            "high_risk_applicants": risk["high"],
            "compliance_pct": round(compliance["on_time"] / due * 100, 1) if due else 100.0,
            "average_progress_pct": round(progress_sum / n, 1) if n else 0.0,
            "pending_activities": acts["pending"] + acts["overdue"],
            "followups_done": followups_total,
            "followups_unanswered": unanswered,
        },
        "charts": {
            "by_program": [{"label": k, "value": v} for k, v in sorted(by_program.items())],
            "progress_buckets": [{"label": k, "value": buckets[k]} for k in ("0-25%", "25-50%", "50-75%", "75-100%")],
            "status": [{"label": k, "value": v} for k, v in status.items()],
            "risk": [{"label": k, "value": risk[k]} for k in ("low", "medium", "high")],
            "activities": [{"label": k, "value": acts[k]} for k in ("completed", "pending", "overdue")],
            "compliance": [{"label": k, "value": compliance[k]} for k in ("on_time", "late", "overdue", "upcoming")],
            "followups_by_tutor": [{"label": k, "value": v["total"], "unanswered": v["unanswered"]}
                                   for k, v in sorted(by_tutor.items())],
        },
        "at_risk": at_risk[:15],
    }


@router.get("")
def dashboard(program_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Indicadores según permisos: admin global, coordinador sus programas, tutor sus postulantes,
    postulante su propio avance."""
    return build_dashboard(db, user, program_id)
