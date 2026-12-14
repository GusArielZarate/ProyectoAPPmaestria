# Evidencias de validación (Parte 7)

Las pruebas automáticas están en `backend/tests/test_plataforma.py` y ejercitan la API completa sobre una base de
datos con los datos de prueba. Se ejecutaron con éxito sobre SQLite y PostgreSQL 16
(resultado en [evidencias/resultado_pruebas.txt](evidencias/resultado_pruebas.txt)). Además se probó en navegador
(Chrome) el flujo postulante, carga de evidencia, revisión del tutor, historial, reporte PDF.

Procesos verificados:

1. Registro e inicio de sesión de los roles (`test_registro_y_login`).
2. Control de acceso a funcionalidades y datos (`test_control_de_acceso`).
3. Creación de programas, convocatorias y cursos (`test_crear_programa_convocatoria_curso`).
4. Inscripción de postulantes (`test_inscripcion_evidencias_y_avance`).
5. Carga, revisión y aprobación de evidencias (`test_inscripcion_evidencias_y_avance`).
6. Registro de seguimientos y observaciones (`test_seguimientos_e_historial`).
7. Actualización del historial de trazabilidad (`test_seguimientos_e_historial`).
8. Cálculo del porcentaje de avance (`test_inscripcion_evidencias_y_avance`).
9. Clasificación de riesgo (`test_clasificacion_riesgo`).
10. Notificaciones y alertas sin duplicados (`test_alertas_vencimiento`).
11. Actualización de indicadores del dashboard (`test_dashboard_se_actualiza`).
12. Generación de reportes PDF y Excel (`test_reportes`).

## Archivos de evidencia

- Reportes generados desde los datos de prueba:
  [reporte individual](evidencias/reporte_individual_postulante.pdf),
  [matriz PDF](evidencias/matriz_seguimiento.pdf), [matriz Excel](evidencias/matriz_seguimiento.xlsx),
  [trazabilidad PDF](evidencias/informe_trazabilidad.pdf), [trazabilidad Excel](evidencias/informe_trazabilidad.xlsx)
- Funcionamiento de las alertas y la deduplicación: [evidencias/alertas_ejecucion.txt](evidencias/alertas_ejecucion.txt)
- Capturas de pantalla por rol: [evidencias/capturas/](evidencias/capturas/)

## Guion sugerido para la demostración

1. Ingresar como postulante nuevo (Crear cuenta), completar perfil, inscribirse en una convocatoria abierta.
   Mostrar el correo recibido (Mailpit en http://localhost:8025, o *Notificaciones*).
2. Abrir *Cursos y actividades* y cargar un PDF. Mostrar el estado "En revisión".
3. Ingresar como coordinador, *Postulantes*, asignar tutor al nuevo postulante.
4. Ingresar como tutor, *Evidencias*, revisar y aprobar con nota. Volver al postulante: el avance subió.
5. Registrar un seguimiento por WhatsApp con compromisos; como postulante, responderlo.
6. Mostrar la pestaña Historial: todas las acciones anteriores con usuario y hora, sin registro manual.
7. Ingresar como coordinador, *Riesgo y alertas*: explicar los criterios, ejecutar las alertas dos veces
   (la segunda muestra duplicados evitados) y con fecha simulada +5 días.
8. Dashboard: indicadores y gráficos; filtrar por programa.
9. Reportes: descargar matriz en Excel, trazabilidad en PDF y el reporte individual; señalar el número de reporte
   y el origen de los datos, y que la generación aparece en la bitácora.
10. Como postulante, intentar abrir `/postulantes`: la interfaz lo redirige y la API responde 403.
