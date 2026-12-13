"""Planificador de tareas periódicas (APScheduler en el mismo proceso).

En AWS se podrá reemplazar por EventBridge Scheduler invocando POST /api/alerts/run.
"""
import logging

from apscheduler.schedulers.background import BackgroundScheduler

from ..config import get_settings
from ..database import SessionLocal
from .alerts import run_deadline_alerts

log = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def _job() -> None:
    with SessionLocal() as db:
        run_deadline_alerts(db)


def start_scheduler() -> None:
    global _scheduler
    s = get_settings()
    if not s.scheduler_enabled or _scheduler:
        return
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(_job, "cron", hour=s.alerts_hour_utc, minute=0, id="deadline_alerts", replace_existing=True)
    _scheduler.start()
    log.info("Planificador iniciado: alertas diarias a las %02d:00 UTC", s.alerts_hour_utc)


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
