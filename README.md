# Plataforma de Gestión y Seguimiento de Cursos Preparatorios de Maestrías

Aplicación web para administrar programas de maestría, convocatorias y cursos preparatorios; gestionar postulantes y
sus evidencias; registrar el seguimiento de tutores; clasificar el riesgo de incumplimiento con un semáforo; enviar
notificaciones y alertas automáticas; y generar dashboard y reportes PDF/Excel con trazabilidad completa.

| Capa | Tecnología |
|---|---|
| Frontend | Angular 22 (standalone + signals) · Angular Material · Chart.js |
| Backend | Python 3.13 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic 2 |
| Base de datos | PostgreSQL 16 (SQLite para desarrollo rápido y pruebas) |
| Reportes | ReportLab (PDF) · openpyxl (Excel) |
| Tareas programadas | APScheduler (alertas diarias) |
| Correo | SMTP (Mailpit en local) o archivos `.eml`; preparado para AWS SES |
| Archivos | Disco privado del servidor; preparado para AWS S3 |

Documentación técnica: [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) · Evidencias de validación: [docs/VALIDACION.md](docs/VALIDACION.md)

## Estructura

```
backend/            API FastAPI
  app/
    main.py         arranque, CORS, manejo de errores, cabeceras de seguridad
    models.py       modelo de datos (SQLAlchemy)
    schemas.py      validaciones de entrada/salida (Pydantic)
    security.py     JWT, contraseñas, dependencias de rol
    access.py       alcance de datos por rol (qué registros ve cada usuario)
    audit.py        bitácora de auditoría
    routers/        endpoints por módulo
    services/       avance y riesgo, alertas, notificaciones, correo, almacenamiento, reportes, planificador
    seed.py         datos de prueba
  alembic/          migraciones de base de datos
  tests/            pruebas automáticas de los 12 procesos de validación
frontend/           SPA Angular
  src/app/core/     servicios (API, auth), guards, interceptores, modelos, componentes compartidos
  src/app/layout/   menú lateral filtrado por rol
  src/app/pages/    pantallas
docs/               arquitectura, validación y evidencias
docker-compose.yml  PostgreSQL + API + Frontend + Mailpit
```

## Ejecución rápida con Docker

```bash
docker compose up --build
```

- Aplicación: http://localhost:8080
- API y documentación Swagger: http://localhost:8000/docs
- Correos enviados (Mailpit): http://localhost:8025

La API aplica las migraciones y carga los datos de prueba al iniciar.

## Ejecución en desarrollo (sin Docker)

Requisitos: Python 3.12+ y Node.js 22+.

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # por defecto usa SQLite y guarda correos en ./outbox
python -m app.seed --reset         # crea tablas y datos de prueba
uvicorn app.main:app --reload      # http://localhost:8000/docs

# Frontend (otra terminal)
cd frontend
npm install
npm start                          # http://localhost:4200 (redirige /api al backend)
```

Para usar PostgreSQL en desarrollo, defina `DATABASE_URL=postgresql+psycopg2://usuario:clave@localhost:5432/maestria`
y ejecute `alembic upgrade head` antes de `python -m app.seed`.

## Usuarios de prueba

Contraseña de todos: **Maestria2026**

| Rol | Correo |
|---|---|
| Administrador | admin@maestria.edu |
| Coordinador (MBA y Ciencia de Datos) | coordinador@maestria.edu |
| Coordinadora (Educación) | coordinadora2@maestria.edu |
| Tutor | tutor@maestria.edu · tutora2@maestria.edu · tutor3@maestria.edu |
| Postulantes | camila.vega@correo.com (riesgo alto), luis.ortega@correo.com (medio), bruno.castillo@correo.com (bajo), andrea.morales@correo.com (aprobada) y otros 8 |

Las fechas de los datos de prueba son relativas al día en que se cargan, por lo que siempre hay actividades
vencidas, próximas a vencer y al día.

## Pruebas

```bash
cd backend
pytest                                  # SQLite temporal
TEST_DATABASE_URL=postgresql+psycopg2://... pytest   # contra PostgreSQL
```

## Preparado para AWS (no habilitado)

El almacenamiento de documentos y el envío de correo están detrás de interfaces (`StorageBackend`, `EmailBackend`).
Para migrar bastará con implementar `S3Storage` y `SesEmailBackend` (ya existen como esqueleto) y cambiar
`STORAGE_BACKEND=s3` y `EMAIL_BACKEND=ses`. Ver la sección "Migración a AWS" en la documentación técnica.
