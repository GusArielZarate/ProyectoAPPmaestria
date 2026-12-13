"""Notificaciones por correo con deduplicación y registro en la trazabilidad."""
import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import log_action
from ..config import get_settings
from ..models import Notification, User
from .email import get_email_backend

log = logging.getLogger(__name__)


def notify(db: Session, recipient: User, kind: str, subject: str, body: str, *, dedupe_key: str,
           enrollment_id: int | None = None, applicant_id: int | None = None) -> Notification | None:
    """Envía un correo una sola vez por dedupe_key. Devuelve None si ya se había enviado.

    La restricción UNIQUE de notifications.dedupe_key garantiza que no haya duplicados
    incluso si dos procesos intentan enviar la misma alerta en paralelo.
    """
    if db.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe_key)):
        return None
    footer = f"\n\n--\n{get_settings().app_name}\n{get_settings().frontend_url}"
    n = Notification(recipient_id=recipient.id, enrollment_id=enrollment_id, kind=kind, subject=subject,
                     body=body + footer, dedupe_key=dedupe_key, status="pending")
    try:
        with db.begin_nested():
            db.add(n)
            db.flush()
    except IntegrityError:
        return None
    try:
        get_email_backend().send(recipient.email, subject, n.body)
        n.status = "sent"
    except Exception as exc:  # noqa: BLE001 - se registra el fallo sin interrumpir la operación
        log.exception("Fallo al enviar correo")
        n.status = "failed"
        n.error = str(exc)[:500]
    log_action(db, None, "notification_sent" if n.status == "sent" else "notification_failed",
               "notification", n.id, f"Correo '{subject}' a {recipient.email} ({kind})",
               applicant_id=applicant_id, enrollment_id=enrollment_id,
               data={"kind": kind, "status": n.status, "dedupe_key": dedupe_key})
    return n
