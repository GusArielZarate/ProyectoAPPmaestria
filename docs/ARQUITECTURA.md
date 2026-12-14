# Documentación técnica

## 1. Arquitectura

La aplicación tiene dos partes:

- Un frontend en Angular que usan los cuatro roles (administrador, coordinador, tutor y postulante).
- Una API en FastAPI que guarda los datos en PostgreSQL, guarda los archivos en una carpeta privada,
  envía correos y ejecuta un proceso diario de alertas.

El frontend nunca accede directamente a la base de datos ni a los archivos; todo pasa por la API, que
aplica las reglas de negocio, los permisos y la auditoría.

Todos los módulos comparten el mismo modelo de datos. Por ejemplo, al aprobar una evidencia se registra la
auditoría, se envía un correo, se recalcula el avance y el riesgo, y si corresponde el postulante pasa a aprobado.

El avance, los días restantes, el riesgo y los indicadores se calculan en cada consulta a partir de los datos
guardados (`services/progress.py`). No hay valores escritos a mano.

Decisiones principales:

- FastAPI: API REST sencilla, valida datos con Pydantic y genera la documentación Swagger.
- SQLAlchemy y Alembic: acceso a datos y migraciones; funciona con PostgreSQL y SQLite.
- JWT: el frontend envía el token en cada petición; no hace falta guardar sesiones en el servidor.
- La bitácora la genera el servidor: cada acción importante llama a `log_action`.
- El almacenamiento de archivos y el correo están detrás de interfaces, para poder cambiarlos sin tocar los módulos.
- El proceso de alertas corre dentro de la misma API para simplificar la entrega.

## 2. Módulos

- Autenticación y usuarios: `routers/auth.py`, `routers/users.py`.
- Programas, convocatorias, cursos y actividades: `routers/academic.py`.
- Inscripciones y avance: `routers/enrollments.py`, `services/progress.py`.
- Evidencias: `routers/evidences.py`, `services/storage.py`.
- Seguimientos: `routers/followups.py`.
- Notificaciones y alertas: `services/notifications.py`, `services/alerts.py`, `services/scheduler.py`.
- Riesgo: `services/progress.py`, `routers/admin.py`.
- Dashboard: `routers/dashboard.py`.
- Reportes: `routers/reports.py`, `services/reports.py`.
- Auditoría: `audit.py`, `routers/admin.py`.

## 3. Roles y permisos

Los permisos se revisan en el backend (`require_roles` y los filtros de `access.py`) y también en la interfaz
(menú por rol y guards en las rutas). Si alguien manipula la interfaz, la API responde 403.

- Administrador: ve y gestiona todo, incluidos usuarios, roles y la bitácora completa.
- Coordinador: gestiona sus programas, convocatorias y cursos, asigna tutores, revisa evidencias,
  registra seguimientos y genera reportes de sus programas.
- Tutor: ve solo a sus postulantes asignados, revisa sus evidencias, registra seguimientos y genera sus reportes.
- Postulante: actualiza su perfil, se inscribe, carga evidencias, responde seguimientos y descarga su propio reporte.

## 4. Modelo de datos

Tablas principales:

- `users`: usuarios con su rol y la contraseña cifrada con bcrypt.
- `applicant_profiles`: datos personales y académicos del postulante.
- `programs`, `calls`, `courses`, `activities`: programas, convocatorias, cursos y actividades con su ponderación.
- `enrollments`: inscripción de un postulante en una convocatoria, con su tutor y estado.
- `evidences`: archivos entregados, con estado, nota, observaciones y revisor.
- `followups`: seguimientos del tutor y la respuesta del postulante.
- `notifications`: correos enviados; tienen una clave única para no enviar dos veces lo mismo.
- `risk_settings`: umbrales del semáforo de riesgo.
- `audit_logs`: bitácora de acciones con fecha, usuario, descripción y datos antes y después.

La estructura se crea con `alembic upgrade head`.

## 5. Reglas de cálculo

- Avance de un curso: suma de las ponderaciones de las actividades aprobadas sobre el total, en porcentaje.
- Avance general: promedio del avance de los cursos.
- Nota de un curso: promedio ponderado de las notas (si se aprueba sin nota se toma 100).
- Curso aprobado: todas las actividades obligatorias aprobadas y nota mayor o igual a la mínima.
- Postulante aprobado: todos los cursos aprobados y avance mayor o igual al mínimo de la convocatoria.
- Días restantes: días hasta la próxima fecha límite pendiente.

Semáforo de riesgo (los umbrales se pueden cambiar en "Riesgo y alertas"):

- Alto: tiene actividades vencidas sin entregar, lleva 14 días o más sin actividad, o no respondió
  2 seguimientos seguidos.
- Medio: una actividad vence en 5 días o menos, va 20 puntos o más por debajo del avance esperado,
  tiene menos de 40 % de avance pasada la mitad de la convocatoria, o tiene evidencias rechazadas sin corregir.
- Bajo: ninguna de las anteriores.

El motivo de la clasificación se muestra junto al semáforo y en los reportes.

## 6. Notificaciones y alertas

Se envían correos al registrarse, inscribirse, cargar documentos, aprobar o rechazar evidencias, asignar tutor,
cambiar el estado, registrar un seguimiento y responderlo.

El proceso diario avisa al postulante y a su tutor cuando falta 15, 10, 5, 3 o 1 día para una fecha límite.
Cada aviso tiene una clave única en la base de datos, así que aunque el proceso corra varias veces no se repite
el mismo correo. Cada envío queda en la bitácora.

## 7. Seguridad

- Contraseñas cifradas con bcrypt y de al menos 8 caracteres con letras y números.
- Tokens JWT con expiración.
- El registro público solo crea postulantes; los demás usuarios los crea el administrador.
- Los permisos se revisan en cada endpoint, no solo en la interfaz.
- Los documentos se guardan en una carpeta privada con nombre aleatorio y solo se descargan con un token válido
  y si el usuario tiene permiso. Se valida la extensión, el tamaño (10 MB) y el contenido del archivo.
- Los datos de entrada se validan con Pydantic y los errores se muestran en español.

## 8. Reportes

Los reportes se generan al momento desde la base de datos. Cada uno lleva un número, la fecha, el usuario que lo
generó y los filtros usados, y su generación queda en la bitácora.

- Reporte individual del postulante (PDF): `GET /api/reports/applicant/{inscripción}`
- Matriz de seguimiento (Excel o PDF): `GET /api/reports/matrix`
- Informe de trazabilidad (Excel o PDF): `GET /api/reports/traceability`
- Bitácora completa, solo administrador (Excel o PDF): `GET /api/reports/audit`

## 9. Migración a AWS (pendiente)

El código ya está preparado para usar S3 para los archivos y SES para el correo. Para habilitarlo hay que
completar `S3Storage` y `SesEmailBackend` y cambiar `STORAGE_BACKEND` y `EMAIL_BACKEND` en el `.env`.
La base de datos puede pasar a RDS cambiando solo `DATABASE_URL`.
