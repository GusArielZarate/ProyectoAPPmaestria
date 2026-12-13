"""Esquemas Pydantic: validación de entrada y forma de las respuestas de la API."""
from datetime import date, datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from .models import (ActivityType, CallStatus, CaseStatus, ContactResult, ContactType, EnrollmentStatus,
                     EvidenceStatus, Role)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Auth / usuarios ----------
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=3, max_length=200)
    phone: str | None = Field(default=None, max_length=40)

    @field_validator("password")
    @classmethod
    def strong(cls, v: str) -> str:
        if not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("La contraseña debe contener letras y números")
        return v


class UserOut(ORM):
    id: int
    email: EmailStr
    full_name: str
    role: Role
    phone: str | None
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


class UserCreate(RegisterIn):
    role: Role


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=200)
    phone: str | None = Field(default=None, max_length=40)
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class ProfileIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=200)
    phone: str | None = Field(default=None, max_length=40)
    document_id: str | None = Field(default=None, max_length=30)
    birth_date: date | None = None
    address: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    undergraduate_degree: str | None = Field(default=None, max_length=200)
    university: str | None = Field(default=None, max_length=200)
    graduation_year: int | None = Field(default=None, ge=1950, le=2100)
    current_job: str | None = Field(default=None, max_length=200)


class ProfileOut(ORM):
    document_id: str | None = None
    birth_date: date | None = None
    address: str | None = None
    city: str | None = None
    undergraduate_degree: str | None = None
    university: str | None = None
    graduation_year: int | None = None
    current_job: str | None = None


class MeOut(UserOut):
    profile: ProfileOut | None = None


# ---------- Programas / convocatorias / cursos / actividades ----------
class ProgramIn(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=3, max_length=200)
    description: str | None = None
    coordinator_id: int | None = None
    is_active: bool = True


class ProgramOut(ORM):
    id: int
    code: str
    name: str
    description: str | None
    coordinator_id: int | None
    coordinator_name: str | None = None
    is_active: bool
    created_at: datetime


class CallIn(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    start_date: date
    end_date: date
    min_completion_pct: float = Field(default=100, ge=0, le=100)
    requirements: str | None = None
    status: CallStatus = CallStatus.draft

    @model_validator(mode="after")
    def dates(self) -> Self:
        if self.end_date <= self.start_date:
            raise ValueError("La fecha de cierre debe ser posterior a la de inicio")
        return self


class CallOut(ORM):
    id: int
    program_id: int
    program_name: str | None = None
    name: str
    start_date: date
    end_date: date
    min_completion_pct: float
    requirements: str | None
    status: CallStatus
    enrolled_count: int = 0


class CourseIn(BaseModel):
    call_id: int
    name: str = Field(min_length=3, max_length=200)
    description: str | None = None
    start_date: date
    end_date: date
    passing_score: float = Field(default=70, ge=0, le=100)
    requirements: str | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def dates(self) -> Self:
        if self.end_date < self.start_date:
            raise ValueError("La fecha de fin debe ser posterior a la de inicio")
        return self


class ActivityIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str | None = None
    type: ActivityType = ActivityType.activity
    weight: float = Field(ge=0, le=100)
    due_date: datetime
    is_mandatory: bool = True


class ActivityOut(ORM):
    id: int
    course_id: int
    title: str
    description: str | None
    type: ActivityType
    weight: float
    due_date: datetime
    is_mandatory: bool


class CourseOut(ORM):
    id: int
    call_id: int
    call_name: str | None = None
    program_id: int | None = None
    program_name: str | None = None
    name: str
    description: str | None
    start_date: date
    end_date: date
    passing_score: float
    requirements: str | None
    is_active: bool
    total_weight: float = 0
    activities: list[ActivityOut] = []


# ---------- Inscripciones ----------
class EnrollIn(BaseModel):
    call_id: int


class EnrollmentPatch(BaseModel):
    tutor_id: int | None = None
    status: EnrollmentStatus | None = None
    reason: str | None = Field(default=None, max_length=500)


class EnrollmentSummary(BaseModel):
    id: int
    applicant_id: int
    applicant_name: str
    applicant_email: str
    program_id: int
    program_name: str
    call_id: int
    call_name: str
    tutor_id: int | None
    tutor_name: str | None
    status: EnrollmentStatus
    enrolled_at: datetime
    progress_pct: float
    days_remaining: int | None
    pending: int
    overdue: int
    followups: int
    risk_level: str
    risk_reasons: list[str]


# ---------- Evidencias ----------
class EvidenceOut(ORM):
    id: int
    enrollment_id: int
    activity_id: int
    activity_title: str | None = None
    course_name: str | None = None
    applicant_name: str | None = None
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str
    uploaded_at: datetime
    applicant_comment: str | None
    status: EvidenceStatus
    score: float | None
    observations: str | None
    reviewer_id: int | None
    reviewer_name: str | None = None
    reviewed_at: datetime | None


class EvidenceReview(BaseModel):
    status: EvidenceStatus
    observations: str | None = Field(default=None, max_length=2000)
    score: float | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.status == EvidenceStatus.pending:
            raise ValueError("La revisión debe aprobar o rechazar")
        if self.status == EvidenceStatus.rejected and not (self.observations or "").strip():
            raise ValueError("Debe registrar observaciones al rechazar una evidencia")
        return self


# ---------- Seguimientos ----------
class FollowUpIn(BaseModel):
    contact_at: datetime | None = None
    contact_type: ContactType
    result: ContactResult
    action_taken: str | None = Field(default=None, max_length=2000)
    observations: str | None = Field(default=None, max_length=4000)
    commitments: str | None = Field(default=None, max_length=2000)
    recommendations: str | None = Field(default=None, max_length=2000)
    next_action: str | None = Field(default=None, max_length=1000)
    next_action_date: date | None = None
    applicant_response: str | None = Field(default=None, max_length=2000)
    case_status: CaseStatus = CaseStatus.open


class FollowUpPatch(BaseModel):
    applicant_response: str | None = Field(default=None, max_length=2000)
    case_status: CaseStatus | None = None
    next_action: str | None = Field(default=None, max_length=1000)
    next_action_date: date | None = None
    observations: str | None = Field(default=None, max_length=4000)


class ApplicantResponseIn(BaseModel):
    applicant_response: str = Field(min_length=1, max_length=2000)


class FollowUpOut(ORM):
    id: int
    enrollment_id: int
    number: int
    code: str = ""
    tutor_id: int | None
    tutor_name: str | None = None
    applicant_name: str | None = None
    contact_at: datetime
    contact_type: ContactType
    result: ContactResult
    action_taken: str | None
    observations: str | None
    commitments: str | None
    recommendations: str | None
    next_action: str | None
    next_action_date: date | None
    evidence_filename: str | None
    applicant_response: str | None
    response_at: datetime | None
    case_status: CaseStatus
    created_at: datetime


# ---------- Otros ----------
class RiskSettingsIO(ORM):
    inactivity_days_high: int = Field(ge=1, le=365)
    unanswered_followups_high: int = Field(ge=1, le=50)
    overdue_activities_high: int = Field(ge=1, le=50)
    deadline_near_days_medium: int = Field(ge=0, le=60)
    progress_gap_medium: float = Field(ge=0, le=100)
    low_progress_pct_medium: float = Field(ge=0, le=100)
    rejected_evidences_medium: int = Field(ge=1, le=50)


class NotificationOut(ORM):
    id: int
    recipient_id: int
    recipient_email: str | None = None
    enrollment_id: int | None
    kind: str
    subject: str
    body: str
    status: str
    created_at: datetime
    is_read: bool


class AuditOut(ORM):
    id: int
    timestamp: datetime
    actor_id: int | None
    actor_name: str | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: int | None
    applicant_id: int | None
    enrollment_id: int | None
    description: str
    data: dict | None
    ip_address: str | None


class Page[T](BaseModel):
    items: list[T]
    total: int


Token.model_rebuild()
