# Documentación técnica

## 1. Arquitectura

```mermaid
flowchart LR
  U[Usuarios: admin, coordinador, tutor, postulante] -->|HTTPS| FE[Frontend Angular<br/>SPA responsiva]
  FE -->|REST JSON + JWT| API[API FastAPI]
  API --> DB[(PostgreSQL)]
  API --> ST[[Almacenamiento privado<br/>Local / S3]]
  API --> MAIL[[Correo<br/>SMTP / SES]]
  SCH[Planificador diario<br/>APScheduler] --> API
```

- **Arquitectura en capas**: la SPA Angular consume una API REST. La API concentra las reglas de negocio,
  la autorización y la auditoría; el frontend nunca accede directamente a la base de datos ni a los archivos.
- **Módulos integrados**: todos los módulos comparten el mismo modelo de datos y los mismos servicios. Por ejemplo,
  al aprobar una evidencia se registra la auditoría, se notifica por correo, se recalcula el avance y el riesgo
  y, si corresponde, se cambia automáticamente el estado del postulante; el dashboard y los reportes lo reflejan
  en la siguiente consulta.
- **Cálculos en vivo**: el avance, los días restantes, el riesgo y los indicadores se calculan a partir de los datos
  almacenados en cada consulta (`services/progress.py`); no hay valores escritos a mano.

### Decisiones principales

| Decisión | Motivo |
|---|---|
| FastAPI (no Django) | API REST pura para Angular, validación automática con Pydantic, documentación Swagger generada, menos código. |
| SQLAlchemy 2 + Alembic | ORM tipado y migraciones versionadas; funciona con PostgreSQL y SQLite (pruebas). |
| JWT sin estado | La SPA envía `Authorization: Bearer`; facilita escalar horizontalmente (p. ej. en AWS). |
| Enums guardados como texto | Portabilidad entre motores y migraciones simples. |
| Bitácora generada por el servidor | La trazabilidad no depende de registros manuales: cada servicio llama a `log_action`. |
| Interfaces de almacenamiento y correo | Permiten cambiar a S3/SES sin modificar los módulos. |
| Planificador en el mismo proceso | Simple para la entrega; en AWS puede reemplazarse por EventBridge invocando `POST /api/alerts/run`. |

## 2. Módulos

| Módulo | Backend | Frontend |
|---|---|---|
| Autenticación y usuarios | `routers/auth.py`, `routers/users.py` | login, registro, usuarios, perfil |
| Programas, convocatorias, cursos, actividades | `routers/academic.py` | programas, cursos |
| Inscripciones y seguimiento individual | `routers/enrollments.py`, `services/progress.py` | postulantes, detalle de inscripción |
| Evidencias | `routers/evidences.py`, `services/storage.py` | detalle (cargar / revisar), bandeja de evidencias |
| Seguimientos | `routers/followups.py` | detalle (registrar, responder, cerrar), seguimientos |
| Notificaciones y alertas | `services/notifications.py`, `services/alerts.py`, `services/scheduler.py` | notificaciones, riesgo y alertas |
| Riesgo | `services/progress.py`, `routers/admin.py` | semáforo en todas las vistas, configuración |
| Dashboard | `routers/dashboard.py` | inicio |
| Reportes | `routers/reports.py`, `services/reports.py` | reportes, botones de exportación |
| Auditoría | `audit.py`, `routers/admin.py` | bitácora, historial por postulante |

## 3. Roles y permisos

Los permisos se aplican **en el backend** (dependencias `require_roles` y filtros de `access.py` en cada consulta)
y **en la interfaz** (menú filtrado por rol, `roleGuard` en las rutas y botones condicionados). Un usuario que
manipule la interfaz recibe `403` de la API.

| Funcionalidad | Admin | Coordinador | Tutor | Postulante |
|---|:-:|:-:|:-:|:-:|
| Gestionar usuarios y roles | ✔ | | | |
| Crear/editar programas, convocatorias, cursos, actividades | ✔ | ✔ (sus programas) | | |
| Configurar criterios de riesgo / ejecutar alertas | ✔ | ✔ | | |
| Ver postulantes | todos | de sus programas | asignados | solo su inscripción |
| Asignar tutor / cambiar estado de inscripción | ✔ | ✔ (sus programas) | | |
| Revisar (aprobar/rechazar) evidencias | ✔ | ✔ (sus programas) | ✔ (asignados) | |
| Registrar seguimientos | ✔ | ✔ | ✔ (asignados) | |
| Responder seguimientos | | | | ✔ (los suyos) |
| Actualizar perfil, inscribirse, cargar evidencias | | | | ✔ |
| Dashboard | global | sus programas | sus postulantes | su avance |
| Matriz y trazabilidad PDF/Excel | ✔ | ✔ (alcance propio) | ✔ (alcance propio) | |
| Reporte individual PDF | ✔ | ✔ | ✔ | el suyo |
| Bitácora de auditoría | completa + exportación | acciones sobre sus programas | | |

## 4. Modelo de datos

```mermaid
erDiagram
  users ||--o| applicant_profiles : "perfil"
  users ||--o{ programs : "coordina"
  programs ||--o{ calls : "convocatorias"
  calls ||--o{ courses : "cursos"
  courses ||--o{ activities : "actividades/proyectos"
  users ||--o{ enrollments : "postulante"
  users ||--o{ enrollments : "tutor"
  calls ||--o{ enrollments : "inscripciones"
  enrollments ||--o{ evidences : "evidencias"
  activities ||--o{ evidences : ""
  users ||--o{ evidences : "revisor"
  enrollments ||--o{ followups : "seguimientos"
  users ||--o{ followups : "tutor responsable"
  users ||--o{ notifications : "destinatario"
  users ||--o{ audit_logs : "actor"
```

| Tabla | Contenido principal |
|---|---|
| `users` | correo (único), hash bcrypt de la contraseña, nombre, rol, teléfono, activo, último acceso |
| `applicant_profiles` | datos personales y académicos del postulante (documento único) |
| `programs` | código (único), nombre, coordinador, activo |
| `calls` (convocatorias) | programa, fechas de inicio y cierre, % mínimo de avance, requisitos, estado (borrador/abierta/cerrada) |
| `courses` | convocatoria, fechas, nota mínima, requisitos |
| `activities` | curso, tipo (actividad/proyecto/examen), ponderación (suma ≤ 100 % por curso), fecha límite, obligatoria |
| `enrollments` | postulante + convocatoria (únicos), tutor, estado, fecha de inscripción |
| `evidences` | archivo (clave privada, nombre, tipo, tamaño, SHA-256), fecha de carga, estado, nota, observaciones, revisor, fecha de revisión |
| `followups` | número correlativo por inscripción (código SEG-iiii-nnn), fecha, tutor, tipo y resultado de contacto, acción, observaciones, compromisos, recomendaciones, próxima acción, evidencia, respuesta del postulante, estado del caso |
| `notifications` | destinatario, tipo, asunto, cuerpo, estado de envío, `dedupe_key` **única** |
| `risk_settings` | umbrales configurables del semáforo |
| `audit_logs` | fecha y hora, actor (id, nombre, rol), acción, entidad, postulante e inscripción relacionados, descripción, datos antes/después (JSON), IP |

La estructura se crea con `alembic upgrade head` (migración `alembic/versions/*_esquema_inicial.py`).

## 5. Reglas de cálculo

**Estado de una actividad** (según su última evidencia): aprobada, en revisión, rechazada o sin entregar.

- **Avance de un curso** = Σ ponderación de actividades aprobadas / Σ ponderaciones × 100.
- **Avance general** = promedio del avance de los cursos de la convocatoria.
- **Nota de un curso** = Σ (ponderación × nota) / Σ ponderaciones (si se aprueba sin nota se toma 100).
- **Curso aprobado**: todas las actividades obligatorias aprobadas y nota ≥ nota mínima.
- **Postulante aprobado** (automático): todos los cursos aprobados y avance ≥ % mínimo de la convocatoria.
- **Días restantes**: días hasta la fecha límite más próxima de una actividad pendiente.
- **Cumplimiento de fechas** por actividad: a tiempo (primera entrega antes del plazo), tardía, vencida (sin entrega
  y plazo vencido) o por vencer. El indicador de cumplimiento = a tiempo / (a tiempo + tardías + vencidas).

### Semáforo de riesgo (umbrales editables en *Riesgo y alertas*)

| Nivel | Condición (cualquiera) | Valor por defecto |
|---|---|---|
| 🔴 Alto | actividades vencidas sin entregar ≥ N | 1 |
| | días sin actividad (último acceso, entrega o respuesta) ≥ N | 14 |
| | seguimientos consecutivos sin respuesta ≥ N | 2 |
| 🟡 Medio | una actividad pendiente vence en ≤ N días | 5 |
| | avance esperado (tiempo transcurrido de la convocatoria) − avance real ≥ N puntos | 20 |
| | avance < N % habiendo transcurrido la mitad de la convocatoria | 40 |
| | evidencias rechazadas pendientes de corrección ≥ N | 1 |
| 🟢 Bajo | ninguna de las anteriores | |

El motivo de cada clasificación se muestra junto al semáforo y en los reportes.

## 6. Notificaciones y alertas

Correos automáticos al: completar el registro, inscribirse (postulante y coordinador), cargar documentación
(postulante, tutor y coordinador), aprobar o rechazar una evidencia, asignar tutor, cambiar el estado, registrar un
seguimiento por correo y responder un seguimiento.

**Alertas de vencimiento**: el job diario revisa cada actividad pendiente de cada inscripción activa y toma el
umbral aplicable de {15, 10, 5, 3, 1} días (el menor umbral ≥ días restantes). Si un día el proceso no corre, se envía
el umbral que corresponde sin repetir los anteriores. Se notifica al postulante y a su tutor.

**Sin duplicados**: cada notificación tiene una clave `deadline:{actividad}:{destinatario}:{umbral}` (o equivalente por
evento) con restricción `UNIQUE` en la base de datos, de modo que aunque el proceso corra varias veces, o en paralelo,
la misma alerta no se envía dos veces al mismo destinatario. Cada envío queda en la bitácora.

## 7. Seguridad

- Contraseñas con bcrypt; política mínima de 8 caracteres con letras y números; tokens JWT con expiración.
- Registro público solo crea postulantes; los demás roles los crea el administrador.
- Autorización por rol y por alcance de datos en cada endpoint (no solo en la interfaz).
- **Documentos privados**: se guardan fuera de cualquier carpeta pública con nombre aleatorio (UUID) y permisos 600;
  solo se descargan por `GET /api/evidences/{id}/download`, que exige token y verifica que el usuario pueda ver esa
  inscripción. Cada descarga queda registrada. Se valida extensión, tamaño (10 MB) y firma del contenido, y se guarda
  el hash SHA-256 para verificar integridad.
- Validación de datos con Pydantic (fechas coherentes, rangos de notas y ponderaciones, longitudes) y mensajes de
  error uniformes en español; la interfaz muestra los errores de la API.
- Cabeceras `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; CORS restringido por configuración.

## 8. Reportes

Todos se generan al momento desde la base de datos y llevan un **número de reporte**, fecha y hora, usuario que lo
generó, filtros y tablas de origen, para identificar el origen de los datos; la generación queda en la bitácora.

| Reporte | Formato | Endpoint |
|---|---|---|
| Reporte individual del postulante | PDF | `GET /api/reports/applicant/{inscripción}` |
| Matriz consolidada de seguimiento | Excel / PDF | `GET /api/reports/matrix?format=xlsx|pdf` |
| Informe de trazabilidad (+ bitácora relacionada) | Excel / PDF | `GET /api/reports/traceability?format=xlsx|pdf` |
| Bitácora de auditoría completa (admin) | Excel / PDF | `GET /api/reports/audit` |

## 9. Migración a AWS (pendiente, no implementada)

| Componente | Local (actual) | AWS (futuro) | Cambio |
|---|---|---|---|
| Archivos | `LocalStorage` | S3 privado con cifrado y URLs prefirmadas | implementar `S3Storage`, `STORAGE_BACKEND=s3`, `AWS_S3_BUCKET` |
| Correo | SMTP / `.eml` | SES | implementar `SesEmailBackend`, `EMAIL_BACKEND=ses` |
| Base de datos | PostgreSQL en Docker | RDS PostgreSQL | solo `DATABASE_URL` |
| Alertas | APScheduler | EventBridge Scheduler → `POST /api/alerts/run` | `SCHEDULER_ENABLED=false` |
| Secretos | `.env` | Secrets Manager / variables del servicio | sin cambios de código |
| Despliegue | Docker Compose | ECS Fargate o App Runner (API) + S3/CloudFront (Angular) | imágenes Docker existentes |
