import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from .audit import current_ip
from .config import get_settings
from .database import Base, engine
from .routers import academic, admin, auth, dashboard, enrollments, evidences, followups, reports, users
from .services.scheduler import start_scheduler, stop_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # en producción se usan migraciones Alembic (alembic upgrade head)
    start_scheduler()
    yield
    stop_scheduler()


settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan,
              description="API de gestión y seguimiento de cursos preparatorios de maestrías.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["Content-Disposition"])


@app.middleware("http")
async def context_middleware(request: Request, call_next):
    fwd = request.headers.get("x-forwarded-for")
    current_ip.set(fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else None))
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = [{"campo": ".".join(str(x) for x in e["loc"][1:]), "mensaje": e["msg"].replace("Value error, ", "")}
              for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Datos inválidos", "errors": errors})


@app.exception_handler(SQLAlchemyError)
async def db_handler(_: Request, exc: SQLAlchemyError):
    log.exception("Error de base de datos", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Error interno al acceder a la base de datos"})


for r in (auth, users, academic, enrollments, evidences, followups, dashboard, reports, admin):
    app.include_router(r.router)


@app.get("/api/health", tags=["Sistema"])
def health():
    return {"status": "ok", "storage": settings.storage_backend, "email": settings.email_backend}
