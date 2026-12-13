"""Pruebas de los 12 procesos de validación exigidos (Parte 7)."""
from datetime import datetime, timedelta

from openpyxl import load_workbook
import io

from app.models import AuditLog, Notification
from app.services.alerts import applicable_threshold
from app.utils import utcnow

from .conftest import login

PDF = b"%PDF-1.4\n% prueba\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


# 1. Registro e inicio de sesión de los diferentes roles
def test_registro_y_login(client, mailbox):
    r = client.post("/api/auth/register", json={"email": "nuevo@correo.com", "password": "Clave1234",
                                                "full_name": "Nuevo Postulante"})
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "applicant"
    assert any(to == "nuevo@correo.com" and "Registro" in s for to, s in mailbox.sent)
    assert client.post("/api/auth/register", json={"email": "nuevo@correo.com", "password": "Clave1234",
                                                   "full_name": "Otro"}).status_code == 409
    assert client.post("/api/auth/register", json={"email": "x@correo.com", "password": "corta",
                                                   "full_name": "X"}).status_code == 422
    for email in ("admin@maestria.edu", "coordinador@maestria.edu", "tutor@maestria.edu", "andrea.morales@correo.com"):
        h = login(client, email)
        assert client.get("/api/auth/me", headers=h).json()["email"] == email
    assert client.post("/api/auth/login", data={"username": "admin@maestria.edu", "password": "mala"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


# 2. Control de acceso a funcionalidades y datos
def test_control_de_acceso(client, admin, coord, coord2, tutor):
    app_h = login(client, "andrea.morales@correo.com")
    assert client.get("/api/users", headers=app_h).status_code == 403
    assert client.post("/api/programs", json={"code": "X", "name": "XYZ"}, headers=tutor).status_code == 403
    assert client.get("/api/audit", headers=tutor).status_code == 403
    assert client.get("/api/reports/matrix", headers=app_h).status_code == 403
    # el postulante solo ve su inscripción
    mine = client.get("/api/enrollments", headers=app_h).json()
    assert len(mine) == 1 and mine[0]["applicant_name"] == "Andrea Morales"
    others = client.get("/api/enrollments", headers=admin).json()
    foreign = next(e for e in others if e["applicant_name"] != "Andrea Morales")
    assert client.get(f"/api/enrollments/{foreign['id']}", headers=app_h).status_code == 403
    # el tutor solo ve sus postulantes asignados
    t = client.get("/api/enrollments", headers=tutor).json()
    assert t and all(e["tutor_name"] == "Tomás Tutor" for e in t)
    # la coordinadora 2 solo ve su programa (Educación) y no puede editar programas ajenos
    c2 = client.get("/api/enrollments", headers=coord2).json()
    assert c2 and all(e["program_name"] == "Maestría en Educación" for e in c2)
    mba = next(p for p in client.get("/api/programs", headers=admin).json() if p["code"] == "MBA")
    assert client.put(f"/api/programs/{mba['id']}", json={"code": "MBA", "name": "Hack"}, headers=coord2).status_code == 403
    # documentos: no hay acceso sin autenticación ni a evidencias ajenas
    ev = client.get("/api/evidences", headers=admin).json()[0]
    assert client.get(f"/api/evidences/{ev['id']}/download").status_code == 401
    owner = client.get(f"/api/enrollments/{ev['enrollment_id']}", headers=admin).json()["applicant"]["email"]
    if owner != "andrea.morales@correo.com":
        assert client.get(f"/api/evidences/{ev['id']}/download", headers=app_h).status_code == 403


# 3. Creación de programas, convocatorias y cursos
def test_crear_programa_convocatoria_curso(client, coord):
    p = client.post("/api/programs", json={"code": "MDER", "name": "Maestría en Derecho"}, headers=coord)
    assert p.status_code == 201, p.text
    pid = p.json()["id"]
    today = utcnow().date()
    bad = client.post(f"/api/programs/{pid}/calls", json={"name": "Mal", "start_date": str(today),
                                                         "end_date": str(today - timedelta(days=1))}, headers=coord)
    assert bad.status_code == 422
    call = client.post(f"/api/programs/{pid}/calls", json={
        "name": "Convocatoria prueba", "start_date": str(today - timedelta(days=1)),
        "end_date": str(today + timedelta(days=60)), "status": "open", "min_completion_pct": 100}, headers=coord)
    assert call.status_code == 201
    course = client.post("/api/courses", json={"call_id": call.json()["id"], "name": "Introducción al Derecho",
                                               "start_date": str(today), "end_date": str(today + timedelta(days=50)),
                                               "passing_score": 70}, headers=coord)
    assert course.status_code == 201
    cid = course.json()["id"]
    due = (utcnow() + timedelta(days=10)).isoformat()
    a1 = client.post(f"/api/courses/{cid}/activities", json={"title": "Ensayo", "weight": 60, "due_date": due}, headers=coord)
    a2 = client.post(f"/api/courses/{cid}/activities", json={"title": "Proyecto final", "type": "project", "weight": 40,
                                                              "due_date": (utcnow() + timedelta(days=3)).isoformat()},
                     headers=coord)
    assert a1.status_code == 201 and a2.status_code == 201
    over = client.post(f"/api/courses/{cid}/activities", json={"title": "Extra", "weight": 10, "due_date": due}, headers=coord)
    assert over.status_code == 400  # ponderaciones > 100 %
    assert client.get(f"/api/courses/{cid}", headers=coord).json()["total_weight"] == 100


def _new_call(client, admin):
    return next(c for c in client.get("/api/calls", headers=admin).json() if c["name"] == "Convocatoria prueba")


# 4-5-8. Inscripción, carga/revisión de evidencias y cálculo de avance
def test_inscripcion_evidencias_y_avance(client, admin, coord, mailbox, db):
    h = login(client, "nuevo@correo.com", "Clave1234")
    assert client.put("/api/users/me/profile", json={"document_id": "1799999999", "city": "Quito",
                                                     "university": "UCE"}, headers=h).status_code == 200
    call = _new_call(client, admin)
    calls_visible = client.get("/api/calls", headers=h).json()
    assert all(c["status"] == "open" for c in calls_visible)
    r = client.post("/api/enrollments", json={"call_id": call["id"]}, headers=h)
    assert r.status_code == 201, r.text
    eid = r.json()["id"]
    assert client.post("/api/enrollments", json={"call_id": call["id"]}, headers=h).status_code == 409
    assert any(to == "nuevo@correo.com" and "Inscripción" in s for to, s in mailbox.sent)

    detail = client.get(f"/api/enrollments/{eid}", headers=h).json()
    acts = detail["progress"]["courses"][0]["activities"]
    assert detail["progress"]["progress_pct"] == 0 and len(acts) == 2
    ensayo = next(a for a in acts if a["title"] == "Ensayo")
    proyecto = next(a for a in acts if a["title"] == "Proyecto final")

    # validaciones de archivo
    bad = client.post(f"/api/enrollments/{eid}/evidences", data={"activity_id": ensayo["id"]},
                      files={"file": ("virus.exe", b"MZ", "application/octet-stream")}, headers=h)
    assert bad.status_code == 400
    fake = client.post(f"/api/enrollments/{eid}/evidences", data={"activity_id": ensayo["id"]},
                       files={"file": ("cert.pdf", b"no soy pdf", "application/pdf")}, headers=h)
    assert fake.status_code == 400

    up = client.post(f"/api/enrollments/{eid}/evidences", data={"activity_id": ensayo["id"], "comment": "Mi ensayo"},
                     files={"file": ("ensayo.pdf", PDF, "application/pdf")}, headers=h)
    assert up.status_code == 201, up.text
    ev = up.json()
    assert ev["status"] == "pending" and ev["uploaded_at"] and len(ev["sha256"]) == 64
    assert any("Evidencia recibida" in s for _, s in mailbox.sent)
    assert client.post(f"/api/enrollments/{eid}/evidences", data={"activity_id": ensayo["id"]},
                       files={"file": ("e2.pdf", PDF, "application/pdf")}, headers=h).status_code == 409

    # el propio postulante descarga su archivo; el contenido es el original
    dl = client.get(f"/api/evidences/{ev['id']}/download", headers=h)
    assert dl.status_code == 200 and dl.content == PDF

    # rechazo sin observaciones no permitido; el postulante no puede revisar
    assert client.post(f"/api/evidences/{ev['id']}/review", json={"status": "rejected"}, headers=coord).status_code == 422
    assert client.post(f"/api/evidences/{ev['id']}/review", json={"status": "approved"}, headers=h).status_code == 403
    rv = client.post(f"/api/evidences/{ev['id']}/review", json={"status": "approved", "score": 90,
                                                                "observations": "Buen trabajo"}, headers=coord)
    assert rv.status_code == 200
    assert rv.json()["reviewer_name"] == "Carlos Coordinador" and rv.json()["reviewed_at"]
    assert any("aprobada" in s for to, s in mailbox.sent if to == "nuevo@correo.com")

    p = client.get(f"/api/enrollments/{eid}", headers=h).json()["progress"]
    assert p["progress_pct"] == 60.0  # 60 % de ponderación aprobada
    assert p["completed"] == 1 and p["pending"] == 1
    assert client.get(f"/api/enrollments/{eid}", headers=h).json()["summary"]["status"] == "in_progress"

    # rechazo y nueva carga, luego aprobación => postulante aprobado automáticamente
    up2 = client.post(f"/api/enrollments/{eid}/evidences", data={"activity_id": proyecto["id"]},
                      files={"file": ("proyecto.pdf", PDF, "application/pdf")}, headers=h).json()
    client.post(f"/api/evidences/{up2['id']}/review", json={"status": "rejected", "observations": "Falta anexo"},
                headers=coord)
    assert client.get(f"/api/enrollments/{eid}", headers=h).json()["progress"]["rejected_pending"] == 1
    up3 = client.post(f"/api/enrollments/{eid}/evidences", data={"activity_id": proyecto["id"]},
                      files={"file": ("proyecto_v2.pdf", PDF, "application/pdf")}, headers=h).json()
    client.post(f"/api/evidences/{up3['id']}/review", json={"status": "approved", "score": 80}, headers=coord)
    final = client.get(f"/api/enrollments/{eid}", headers=h).json()
    assert final["progress"]["progress_pct"] == 100.0
    assert final["progress"]["courses"][0]["grade"] == 86.0  # 0.6*90 + 0.4*80
    assert final["summary"]["status"] == "approved"


# 6-7. Seguimientos, observaciones e historial de trazabilidad
def test_seguimientos_e_historial(client, admin, tutor, mailbox):
    mine = client.get("/api/enrollments", headers=tutor).json()
    e = next(x for x in mine if x["applicant_name"] == "Camila Vega")
    other = next(x for x in client.get("/api/enrollments", headers=admin).json() if x["tutor_name"] != "Tomás Tutor")
    body = {"contact_type": "email", "result": "contacted", "action_taken": "Correo de recordatorio",
            "observations": "Tiene 2 actividades vencidas", "commitments": "Entregar el viernes",
            "recommendations": "Priorizar el taller", "next_action": "Llamar el lunes", "case_status": "open"}
    assert client.post(f"/api/enrollments/{other['id']}/followups", json=body, headers=tutor).status_code == 403
    r = client.post(f"/api/enrollments/{e['id']}/followups", json=body, headers=tutor)
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["code"].startswith(f"SEG-{e['id']:04d}-") and f["tutor_name"] == "Tomás Tutor"
    assert any("Seguimiento" in s for to, s in mailbox.sent if to == "camila.vega@correo.com")

    h = login(client, "camila.vega@correo.com")
    resp = client.post(f"/api/followups/{f['id']}/respond", json={"applicant_response": "Entregaré el viernes"}, headers=h)
    assert resp.status_code == 200 and resp.json()["response_at"] and resp.json()["case_status"] == "in_progress"
    closed = client.patch(f"/api/followups/{f['id']}", json={"case_status": "closed"}, headers=tutor)
    assert closed.json()["case_status"] == "closed"

    hist = client.get(f"/api/enrollments/{e['id']}/history", headers=tutor).json()
    actions = [x["action"] for x in hist]
    for a in ("enrollment_created", "evidence_uploaded", "followup_created", "followup_answered",
              "followup_updated", "notification_sent"):
        assert a in actions, a
    assert all(x["actor_name"] and x["timestamp"] for x in hist)
    ts = [x["timestamp"] for x in hist]
    assert ts == sorted(ts)  # orden cronológico


# 9. Clasificación de riesgo
def test_clasificacion_riesgo(client, admin):
    rows = {e["applicant_name"]: e for e in client.get("/api/enrollments", headers=admin).json()}
    assert rows["Diego Herrera"]["risk_level"] == "high"          # inactivo + sin respuesta + vencidas
    assert rows["Javier Mendoza"]["risk_level"] == "high"         # seguimientos sin respuesta
    assert rows["Luis Ortega"]["risk_level"] == "medium"          # fecha límite próxima
    assert rows["Bruno Castillo"]["risk_level"] == "low"
    # criterios configurables: ampliar la ventana de "fecha próxima" cambia la clasificación
    rs = client.get("/api/risk-settings", headers=admin).json()
    client.put("/api/risk-settings", json={**rs, "deadline_near_days_medium": 15}, headers=admin)
    rows2 = {e["applicant_name"]: e for e in client.get("/api/enrollments", headers=admin).json()}
    assert rows2["Bruno Castillo"]["risk_level"] == "medium"
    client.put("/api/risk-settings", json=rs, headers=admin)
    filtered = client.get("/api/enrollments?risk=high", headers=admin).json()
    assert filtered and all(e["risk_level"] == "high" for e in filtered)


# 10. Notificaciones y alertas (con deduplicación)
def test_alertas_vencimiento(client, admin, db):
    assert applicable_threshold(15, [15, 10, 5, 3, 1]) == 15
    assert applicable_threshold(12, [15, 10, 5, 3, 1]) == 15
    assert applicable_threshold(4, [15, 10, 5, 3, 1]) == 5
    assert applicable_threshold(1, [15, 10, 5, 3, 1]) == 1
    assert applicable_threshold(20, [15, 10, 5, 3, 1]) is None
    assert applicable_threshold(-1, [15, 10, 5, 3, 1]) is None

    first = client.post("/api/alerts/run", headers=admin).json()
    assert first["sent_to_applicants"] > 0
    again = client.post("/api/alerts/run", headers=admin).json()
    assert again["sent_to_applicants"] == 0 and again["duplicates_skipped"] >= first["sent_to_applicants"]
    keys = [k for (k,) in db.query(Notification.dedupe_key).filter(Notification.kind.like("deadline_%")).all()]
    assert len(keys) == len(set(keys))
    # avanzar la fecha simulada dispara el siguiente umbral (p. ej. 3 días / 1 día)
    later = (utcnow() + timedelta(days=2)).isoformat()
    third = client.post(f"/api/alerts/run?as_of={later}", headers=admin).json()
    assert third["sent_to_applicants"] > 0
    assert db.query(AuditLog).filter(AuditLog.action == "notification_sent").count() > 0


# 11. Actualización de indicadores del dashboard
def test_dashboard_se_actualiza(client, admin, tutor):
    before = client.get("/api/dashboard", headers=admin).json()["kpis"]
    e = next(x for x in client.get("/api/enrollments", headers=tutor).json() if x["applicant_name"] == "Gabriela León")
    client.post(f"/api/enrollments/{e['id']}/followups", json={"contact_type": "phone", "result": "no_answer"},
                headers=tutor)
    after = client.get("/api/dashboard", headers=admin).json()["kpis"]
    assert after["followups_done"] == before["followups_done"] + 1
    assert after["followups_unanswered"] == before["followups_unanswered"] + 1
    for k in ("total_applicants", "active_courses", "approved_applicants", "at_risk_applicants", "compliance_pct",
              "pending_activities"):
        assert k in after
    t = client.get("/api/dashboard", headers=tutor).json()
    assert t["kpis"]["total_enrollments"] < after["total_enrollments"]  # tutor ve solo lo suyo


# 12. Reportes PDF y Excel
def test_reportes(client, admin, coord, db):
    e = client.get("/api/enrollments", headers=admin).json()[0]
    pdf = client.get(f"/api/reports/applicant/{e['id']}", headers=admin)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    for kind in ("matrix", "traceability"):
        for fmt in ("pdf", "xlsx"):
            r = client.get(f"/api/reports/{kind}?format={fmt}", headers=coord)
            assert r.status_code == 200, (kind, fmt, r.text)
            assert r.content.startswith(b"%PDF" if fmt == "pdf" else b"PK")
    wb = load_workbook(io.BytesIO(client.get("/api/reports/matrix?format=xlsx", headers=admin).content))
    ws = wb.active
    header_row = next(r for r in ws.iter_rows(values_only=True) if r and r[0] == "Postulante")
    assert "Nivel de riesgo" in header_row and "Tutor asignado" in header_row
    data_rows = [r for r in ws.iter_rows(values_only=True) if r and r[1] and "@" in str(r[1])]
    assert len(data_rows) == len(client.get("/api/enrollments", headers=admin).json())  # datos dinámicos
    assert "Origen de los datos" in str(ws["A3"].value)
    assert db.query(AuditLog).filter(AuditLog.action == "report_generated").count() >= 5
    assert client.get("/api/reports/audit?format=xlsx", headers=coord).status_code == 403
