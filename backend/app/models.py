"""Modelo de datos relacional de la plataforma."""
import enum
from datetime import date, datetime

from sqlalchemy import (JSON, Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base
from .utils import utcnow


class Role(str, enum.Enum):
    admin = "admin"
    coordinator = "coordinator"
    tutor = "tutor"
    applicant = "applicant"


class CallStatus(str, enum.Enum):
    draft = "draft"
    open = "open"
    closed = "closed"


class ActivityType(str, enum.Enum):
    activity = "activity"
    project = "project"
    exam = "exam"


class EnrollmentStatus(str, enum.Enum):
    enrolled = "enrolled"
    in_progress = "in_progress"
    approved = "approved"
    failed = "failed"
    withdrawn = "withdrawn"


class EvidenceStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class ContactType(str, enum.Enum):
    phone = "phone"
    email = "email"
    whatsapp = "whatsapp"
    video = "video"
    in_person = "in_person"


class ContactResult(str, enum.Enum):
    contacted = "contacted"
    no_answer = "no_answer"
    rescheduled = "rescheduled"
    wrong_contact = "wrong_contact"


class CaseStatus(str, enum.Enum):
    open = "open"
    in_progress = "in_progress"
    closed = "closed"


class RiskLevel(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"


def _enum(e):
    return Enum(e, native_enum=False, length=20, validate_strings=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(_enum(Role), index=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)

    profile: Mapped["ApplicantProfile | None"] = relationship(back_populates="user", uselist=False,
                                                              cascade="all, delete-orphan")


class ApplicantProfile(Base):
    __tablename__ = "applicant_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    document_id: Mapped[str | None] = mapped_column(String(30), unique=True)
    birth_date: Mapped[date | None] = mapped_column(Date)
    address: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(100))
    undergraduate_degree: Mapped[str | None] = mapped_column(String(200))
    university: Mapped[str | None] = mapped_column(String(200))
    graduation_year: Mapped[int | None] = mapped_column(Integer)
    current_job: Mapped[str | None] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="profile")


class Program(Base):
    __tablename__ = "programs"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    coordinator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    coordinator: Mapped[User | None] = relationship()
    calls: Mapped[list["Call"]] = relationship(back_populates="program", cascade="all, delete-orphan")


class Call(Base):
    """Convocatoria de un programa."""
    __tablename__ = "calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    min_completion_pct: Mapped[float] = mapped_column(Float, default=100.0)
    requirements: Mapped[str | None] = mapped_column(Text)
    status: Mapped[CallStatus] = mapped_column(_enum(CallStatus), default=CallStatus.draft)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    program: Mapped[Program] = relationship(back_populates="calls")
    courses: Mapped[list["Course"]] = relationship(back_populates="call", cascade="all, delete-orphan")
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="call")


class Course(Base):
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(primary_key=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    passing_score: Mapped[float] = mapped_column(Float, default=70.0)
    requirements: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    call: Mapped[Call] = relationship(back_populates="courses")
    activities: Mapped[list["Activity"]] = relationship(back_populates="course", cascade="all, delete-orphan",
                                                         order_by="Activity.due_date")


class Activity(Base):
    """Actividad o proyecto de un curso, con ponderación y fecha límite."""
    __tablename__ = "activities"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    type: Mapped[ActivityType] = mapped_column(_enum(ActivityType), default=ActivityType.activity)
    weight: Mapped[float] = mapped_column(Float, default=0.0)
    due_date: Mapped[datetime] = mapped_column(DateTime)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True)

    course: Mapped[Course] = relationship(back_populates="activities")


class Enrollment(Base):
    """Inscripción de un postulante en una convocatoria (y por tanto en sus cursos)."""
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("applicant_id", "call_id", name="uq_enrollment_applicant_call"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    tutor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    status: Mapped[EnrollmentStatus] = mapped_column(_enum(EnrollmentStatus), default=EnrollmentStatus.enrolled)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime)

    applicant: Mapped[User] = relationship(foreign_keys=[applicant_id])
    tutor: Mapped[User | None] = relationship(foreign_keys=[tutor_id])
    call: Mapped[Call] = relationship(back_populates="enrollments")
    evidences: Mapped[list["Evidence"]] = relationship(back_populates="enrollment", cascade="all, delete-orphan")
    followups: Mapped[list["FollowUp"]] = relationship(back_populates="enrollment", cascade="all, delete-orphan",
                                                       order_by="FollowUp.number")


class Evidence(Base):
    __tablename__ = "evidences"
    id: Mapped[int] = mapped_column(primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id", ondelete="CASCADE"), index=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id", ondelete="CASCADE"), index=True)
    file_key: Mapped[str] = mapped_column(String(255))
    original_filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    applicant_comment: Mapped[str | None] = mapped_column(Text)
    status: Mapped[EvidenceStatus] = mapped_column(_enum(EvidenceStatus), default=EvidenceStatus.pending)
    score: Mapped[float | None] = mapped_column(Float)
    observations: Mapped[str | None] = mapped_column(Text)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)

    enrollment: Mapped[Enrollment] = relationship(back_populates="evidences")
    activity: Mapped[Activity] = relationship()
    reviewer: Mapped[User | None] = relationship()


class FollowUp(Base):
    """Registro de seguimiento realizado por un tutor."""
    __tablename__ = "followups"
    __table_args__ = (UniqueConstraint("enrollment_id", "number", name="uq_followup_number"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    tutor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    contact_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    contact_type: Mapped[ContactType] = mapped_column(_enum(ContactType))
    result: Mapped[ContactResult] = mapped_column(_enum(ContactResult))
    action_taken: Mapped[str | None] = mapped_column(Text)
    observations: Mapped[str | None] = mapped_column(Text)
    commitments: Mapped[str | None] = mapped_column(Text)
    recommendations: Mapped[str | None] = mapped_column(Text)
    next_action: Mapped[str | None] = mapped_column(Text)
    next_action_date: Mapped[date | None] = mapped_column(Date)
    evidence_file_key: Mapped[str | None] = mapped_column(String(255))
    evidence_filename: Mapped[str | None] = mapped_column(String(255))
    applicant_response: Mapped[str | None] = mapped_column(Text)
    response_at: Mapped[datetime | None] = mapped_column(DateTime)
    case_status: Mapped[CaseStatus] = mapped_column(_enum(CaseStatus), default=CaseStatus.open)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    enrollment: Mapped[Enrollment] = relationship(back_populates="followups")
    tutor: Mapped[User | None] = relationship()


class Notification(Base):
    """Correo/notificación enviada. dedupe_key evita envíos duplicados del mismo evento al mismo destinatario."""
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    enrollment_id: Mapped[int | None] = mapped_column(ForeignKey("enrollments.id", ondelete="SET NULL"), index=True)
    kind: Mapped[str] = mapped_column(String(50), index=True)
    subject: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(String(20), default="email")
    status: Mapped[str] = mapped_column(String(20), default="sent")
    error: Mapped[str | None] = mapped_column(Text)
    dedupe_key: Mapped[str] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)

    recipient: Mapped[User] = relationship()


class RiskSettings(Base):
    """Criterios configurables del semáforo de riesgo (una sola fila, id=1)."""
    __tablename__ = "risk_settings"
    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    inactivity_days_high: Mapped[int] = mapped_column(Integer, default=14)
    unanswered_followups_high: Mapped[int] = mapped_column(Integer, default=2)
    overdue_activities_high: Mapped[int] = mapped_column(Integer, default=1)
    deadline_near_days_medium: Mapped[int] = mapped_column(Integer, default=5)
    progress_gap_medium: Mapped[float] = mapped_column(Float, default=20.0)
    low_progress_pct_medium: Mapped[float] = mapped_column(Float, default=40.0)
    rejected_evidences_medium: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class AuditLog(Base):
    """Bitácora de auditoría: quién hizo qué, sobre qué entidad y cuándo."""
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_name: Mapped[str | None] = mapped_column(String(200))
    actor_role: Mapped[str | None] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    applicant_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    enrollment_id: Mapped[int | None] = mapped_column(Integer, index=True)
    description: Mapped[str] = mapped_column(Text)
    data: Mapped[dict | None] = mapped_column(JSON)
    ip_address: Mapped[str | None] = mapped_column(String(64))
