from datetime import UTC, date, datetime


def utcnow() -> datetime:
    """Fecha/hora actual en UTC sin tzinfo (formato almacenado en la BD)."""
    return datetime.now(UTC).replace(tzinfo=None)


def today() -> date:
    return utcnow().date()
