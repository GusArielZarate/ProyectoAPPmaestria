"""Registro en la bitácora de auditoría. Se invoca desde los servicios, no manualmente."""
from contextvars import ContextVar

from sqlalchemy.orm import Session

from .models import AuditLog, User

current_ip: ContextVar[str | None] = ContextVar("current_ip", default=None)


def log_action(db: Session, actor: User | None, action: str, entity_type: str, entity_id: int | None,
               description: str, *, applicant_id: int | None = None, enrollment_id: int | None = None,
               data: dict | None = None) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_name=actor.full_name if actor else "Sistema",
        actor_role=actor.role.value if actor else "system",
        action=action, entity_type=entity_type, entity_id=entity_id,
        applicant_id=applicant_id, enrollment_id=enrollment_id,
        description=description, data=data, ip_address=current_ip.get(),
    )
    db.add(entry)
    return entry
