"""Envío de correos detrás de una interfaz (console | smtp | ses)."""
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage
from pathlib import Path

from ..config import get_settings
from ..utils import utcnow


class EmailBackend(ABC):
    @abstractmethod
    def send(self, to: str, subject: str, body: str) -> None: ...

    @staticmethod
    def build(to: str, subject: str, body: str) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = get_settings().email_from
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        return msg


class ConsoleEmailBackend(EmailBackend):
    """Desarrollo: escribe cada correo como archivo .eml en EMAIL_OUTBOX_PATH."""

    def __init__(self, outbox: str):
        self.outbox = Path(outbox)
        self.outbox.mkdir(parents=True, exist_ok=True)

    def send(self, to: str, subject: str, body: str) -> None:
        msg = self.build(to, subject, body)
        name = f"{utcnow():%Y%m%d-%H%M%S-%f}-{to.replace('@', '_at_')}.eml"
        (self.outbox / name).write_bytes(bytes(msg))


class SmtpEmailBackend(EmailBackend):
    """SMTP genérico (Mailpit en docker-compose, o cualquier servidor institucional)."""

    def send(self, to: str, subject: str, body: str) -> None:
        s = get_settings()
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            if s.smtp_tls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password or "")
            smtp.send_message(self.build(to, subject, body))


class SesEmailBackend(EmailBackend):  # pragma: no cover - pendiente de habilitar
    """AWS SES. Se habilitará cuando se indique (boto3 ses.send_email)."""

    def __init__(self) -> None:
        raise NotImplementedError("El envío por SES aún no está habilitado (EMAIL_BACKEND=console|smtp)")

    def send(self, to: str, subject: str, body: str) -> None: ...


_backend: EmailBackend | None = None


def get_email_backend() -> EmailBackend:
    global _backend
    if _backend is None:
        s = get_settings()
        _backend = {"smtp": SmtpEmailBackend, "ses": SesEmailBackend}.get(
            s.email_backend, lambda: ConsoleEmailBackend(s.email_outbox_path))()
    return _backend


def set_email_backend(backend: EmailBackend | None) -> None:
    """Permite sustituir el backend (pruebas)."""
    global _backend
    _backend = backend
