"""Carga datos de prueba realistas (fechas relativas a hoy para que el semáforo y las alertas
muestren casos variados).

Uso:  python -m app.seed            (solo si la base está vacía)
      python -m app.seed --reset    (borra y vuelve a crear todo)
"""
import io
import random
import sys
from datetime import datetime, timedelta

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import (Activity, ActivityType, ApplicantProfile, AuditLog, Call, CallStatus, CaseStatus,
                     ContactResult, ContactType, Course, Enrollment, EnrollmentStatus, Evidence, EvidenceStatus,
                     FollowUp, Notification, Program, RiskSettings, Role, User)
from .routers.followups import CONTACT_LABELS, RESULT_LABELS
from .security import hash_password
from .services.storage import get_storage, sha256_of
from .utils import utcnow

PASSWORD = "Maestria2026"
random.seed(42)


def fake_pdf(title: str, author: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(72, 760, title)
    c.setFont("Helvetica", 11)
    c.drawString(72, 735, f"Autor: {author}")
    c.drawString(72, 715, "Documento de prueba generado por el script de datos semilla.")
    c.save()
    return buf.getvalue()


def audit(db, ts, actor, action, etype, eid, desc, e=None, applicant_id=None):
    db.add(AuditLog(timestamp=ts, actor_id=actor.id if actor else None,
                    actor_name=actor.full_name if actor else "Sistema",
                    actor_role=actor.role.value if actor else "system", action=action, entity_type=etype,
                    entity_id=eid, applicant_id=e.applicant_id if e else applicant_id,
                    enrollment_id=e.id if e else None, description=desc, ip_address="127.0.0.1"))


def run(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    if db.scalar(select(User.id).limit(1)):
        print("La base ya tiene datos. Use --reset para recrearla.")
        return
    now = utcnow().replace(second=0, microsecond=0)
    today = now.date()
    pw = hash_password(PASSWORD)

    def user(email, name, role, phone=None):
        u = User(email=email, full_name=name, role=role, hashed_password=pw, phone=phone,
                 created_at=now - timedelta(days=60))
        db.add(u)
        return u

    admin = user("admin@maestria.edu", "Ana Administradora", Role.admin)
    coord1 = user("coordinador@maestria.edu", "Carlos Coordinador", Role.coordinator, "0991000001")
    coord2 = user("coordinadora2@maestria.edu", "Lucía Paredes", Role.coordinator, "0991000002")
    tutor1 = user("tutor@maestria.edu", "Tomás Tutor", Role.tutor, "0992000001")
    tutor2 = user("tutora2@maestria.edu", "María Fernanda Ríos", Role.tutor, "0992000002")
    tutor3 = user("tutor3@maestria.edu", "Jorge Salazar", Role.tutor, "0992000003")
    db.add(RiskSettings(id=1))
    db.flush()
    audit(db, now - timedelta(days=60), None, "seed", "system", None, "Carga inicial de datos de prueba")

    programs = [
        Program(code="MBA", name="Maestría en Administración de Empresas", coordinator_id=coord1.id,
                description="Programa profesionalizante en gestión empresarial."),
        Program(code="MCD", name="Maestría en Ciencia de Datos", coordinator_id=coord1.id,
                description="Programa de investigación en analítica y aprendizaje automático."),
        Program(code="MED", name="Maestría en Educación", coordinator_id=coord2.id,
                description="Programa en innovación educativa."),
    ]
    db.add_all(programs)
    db.flush()

    course_tpl = {
        "MBA": [("Fundamentos de Contabilidad y Finanzas", ["Taller de estados financieros", "Caso de análisis financiero",
                                                            "Proyecto: plan financiero"]),
                ("Matemática para los Negocios", ["Cuestionario de álgebra", "Ejercicios de estadística",
                                                  "Examen final"])],
        "MCD": [("Programación en Python", ["Ejercicios de sintaxis", "Mini proyecto de datos", "Proyecto integrador"]),
                ("Estadística y Probabilidad", ["Taller de probabilidad", "Certificado de curso en línea",
                                                "Examen final"])],
        "MED": [("Redacción Académica", ["Ensayo argumentativo", "Reseña de artículo", "Proyecto de investigación"]),
                ("Metodología de la Investigación", ["Certificado de ética en investigación",
                                                     "Propuesta de tema", "Examen final"])],
    }
    # due offsets (days from today) for the 3 activities of each course
    offsets = [[-25, -8, 12], [-18, 4, 30]]
    calls, activities_by_call = {}, {}
    for p in programs:
        call = Call(program_id=p.id, name=f"Convocatoria {today.year}-I", start_date=today - timedelta(days=40),
                    end_date=today + timedelta(days=50), min_completion_pct=100, status=CallStatus.open,
                    requirements="Aprobar todos los cursos preparatorios con nota mínima de 70/100 y entregar "
                                 "todas las actividades obligatorias.")
        old = Call(program_id=p.id, name=f"Convocatoria {today.year - 1}-II", start_date=today - timedelta(days=200),
                   end_date=today - timedelta(days=110), min_completion_pct=100, status=CallStatus.closed)
        db.add_all([call, old])
        db.flush()
        audit(db, now - timedelta(days=45), db.get(User, p.coordinator_id), "call_created", "call", call.id,
              f"Creó la convocatoria {call.name} ({p.name})")
        calls[p.code] = call
        acts = []
        for ci, (cname, anames) in enumerate(course_tpl[p.code]):
            c = Course(call_id=call.id, name=cname, start_date=call.start_date, end_date=call.end_date - timedelta(days=5),
                       passing_score=70, requirements="Nota ponderada >= 70 y actividades obligatorias aprobadas.")
            db.add(c)
            db.flush()
            weights = [30, 30, 40]
            for ai, aname in enumerate(anames):
                atype = ActivityType.project if "royecto" in aname else ActivityType.exam if "xamen" in aname \
                    else ActivityType.activity
                a = Activity(course_id=c.id, title=aname, type=atype, weight=weights[ai],
                             due_date=datetime.combine(today + timedelta(days=offsets[ci][ai]), datetime.min.time())
                             + timedelta(hours=23, minutes=59),
                             description=f"Entregar evidencia en PDF de: {aname.lower()}.")
                db.add(a)
                acts.append(a)
        db.flush()
        activities_by_call[call.id] = acts

    applicants_data = [
        # (nombre, programa, tutor, perfil)
        ("Andrea Morales", "MBA", tutor1, "excelente"),
        ("Bruno Castillo", "MBA", tutor1, "al_dia"),
        ("Camila Vega", "MBA", tutor1, "atrasado"),
        ("Diego Herrera", "MBA", tutor2, "inactivo"),
        ("Elena Torres", "MCD", tutor2, "al_dia"),
        ("Fernando Ruiz", "MCD", tutor2, "rechazado"),
        ("Gabriela León", "MCD", tutor1, "atrasado"),
        ("Hugo Navarro", "MCD", None, "nuevo"),
        ("Isabel Cordero", "MED", tutor3, "al_dia"),
        ("Javier Mendoza", "MED", tutor3, "sin_respuesta"),
        ("Karla Benítez", "MED", tutor3, "excelente"),
        ("Luis Ortega", "MED", tutor3, "parcial"),
    ]
    storage = get_storage()
    universities = ["Universidad Central", "Universidad Técnica del Norte", "Escuela Politécnica Nacional",
                    "Universidad de Cuenca"]
    degrees = {"MBA": "Ingeniería Comercial", "MCD": "Ingeniería en Sistemas", "MED": "Licenciatura en Educación"}
    for idx, (name, pcode, tutor, kind) in enumerate(applicants_data, start=1):
        email = name.lower().replace(" ", ".").replace("á", "a").replace("é", "e").replace("í", "i") \
            .replace("ó", "o").replace("ú", "u") + "@correo.com"
        u = user(email, name, Role.applicant, f"09930000{idx:02d}")
        u.profile = ApplicantProfile(document_id=f"17{idx:08d}", city=random.choice(["Quito", "Guayaquil", "Cuenca"]),
                                     undergraduate_degree=degrees[pcode], university=random.choice(universities),
                                     graduation_year=2015 + idx % 8, current_job="Analista")
        db.flush()
        call = calls[pcode]
        enrolled_at = now - timedelta(days=38 - idx % 5)
        u.last_login_at = now - timedelta(days={"inactivo": 25, "sin_respuesta": 12}.get(kind, idx % 4))
        e = Enrollment(applicant_id=u.id, call_id=call.id, tutor_id=tutor.id if tutor else None,
                       enrolled_at=enrolled_at, status=EnrollmentStatus.enrolled)
        db.add(e)
        db.flush()
        audit(db, u.created_at, u, "user_registered", "user", u.id, f"Registro del postulante {name}",
              applicant_id=u.id)
        audit(db, enrolled_at, u, "enrollment_created", "enrollment", e.id,
              f"Inscripción en {call.program.name} - {call.name}", e)
        coordinator = call.program.coordinator
        if tutor:
            audit(db, enrolled_at + timedelta(days=1), coordinator, "tutor_assigned", "enrollment", e.id,
                  f"Tutor asignado: sin tutor → {tutor.full_name}", e)
        for n_kind, subj in (("registration", "Registro completado"),
                             ("enrollment", f"Inscripción confirmada: {call.program.name}")):
            db.add(Notification(recipient_id=u.id, enrollment_id=e.id if n_kind == "enrollment" else None,
                                kind=n_kind, subject=subj, body=subj, dedupe_key=f"{n_kind}:{u.id if n_kind == 'registration' else e.id}"
                                + (":applicant" if n_kind == "enrollment" else ""), created_at=enrolled_at))

        acts = sorted(activities_by_call[call.id], key=lambda a: a.due_date)
        reviewer = tutor or coordinator

        def submit(a, *, status, days_before_due=2, score=None, obs=None):
            up = min(a.due_date - timedelta(days=days_before_due, hours=random.randint(1, 8)), now - timedelta(hours=3))
            data = fake_pdf(a.title, name)
            key = storage.save(data, prefix=f"evidencias/{u.id}/{e.id}/{a.id}", extension="pdf")
            ev = Evidence(enrollment_id=e.id, activity_id=a.id, file_key=key,
                          original_filename=f"{a.title.lower().replace(' ', '_')}.pdf", content_type="application/pdf",
                          size_bytes=len(data), sha256=sha256_of(data), uploaded_at=up, status=status, score=score,
                          observations=obs)
            if status != EvidenceStatus.pending:
                ev.reviewer_id = reviewer.id
                ev.reviewed_at = min(up + timedelta(days=1), now - timedelta(hours=1))
            db.add(ev)
            db.flush()
            audit(db, up, u, "evidence_uploaded", "evidence", ev.id,
                  f"Cargó la evidencia '{ev.original_filename}' para '{a.title}'", e)
            if status != EvidenceStatus.pending:
                verb = "Aprobó" if status == EvidenceStatus.approved else "Rechazó"
                audit(db, ev.reviewed_at, reviewer, f"evidence_{status.value}", "evidence", ev.id,
                      f"{verb} la evidencia '{ev.original_filename}' de '{a.title}'" + (f". Observaciones: {obs}" if obs else ""), e)
            return ev

        past = [a for a in acts if a.due_date < now]
        future = [a for a in acts if a.due_date >= now]
        if kind == "excelente":
            for a in acts:
                submit(a, status=EvidenceStatus.approved, days_before_due=max((a.due_date - now).days + 3, 2),
                       score=random.choice([85, 90, 95]))
        elif kind == "al_dia":
            for a in past:
                submit(a, status=EvidenceStatus.approved, score=random.choice([75, 80, 88]))
            if future:
                submit(future[0], status=EvidenceStatus.pending, days_before_due=max((future[0].due_date - now).days + 1, 1))
        elif kind == "parcial":
            for a in past:
                submit(a, status=EvidenceStatus.approved, score=72)
        elif kind == "atrasado":
            for a in past[:1]:
                submit(a, status=EvidenceStatus.approved, score=70)
        elif kind == "rechazado":
            for a in past[:-1]:
                submit(a, status=EvidenceStatus.approved, score=78)
            if past:
                submit(past[-1], status=EvidenceStatus.rejected, obs="El documento está incompleto; falta la sección de resultados.")
        elif kind == "sin_respuesta":
            for a in past[:2]:
                submit(a, status=EvidenceStatus.approved, score=74)
        elif kind == "inactivo":
            pass

        if e.evidences:
            e.status = EnrollmentStatus.in_progress
            e.status_changed_at = min(x.uploaded_at for x in e.evidences)
        if kind == "excelente":
            e.status = EnrollmentStatus.approved
            e.status_changed_at = now - timedelta(days=1)
            audit(db, e.status_changed_at, reviewer, "enrollment_status_changed", "enrollment", e.id,
                  "Estado de la inscripción: En curso → Aprobado. Motivo: Cumplió todos los requisitos de aprobación", e)

        # seguimientos
        if tutor:
            plans = {
                "excelente": [(ContactType.email, ContactResult.contacted, "Felicitaciones por el avance", "Gracias, seguiré así", CaseStatus.closed)],
                "al_dia": [(ContactType.whatsapp, ContactResult.contacted, "Recordatorio de próximas entregas", "Entendido", CaseStatus.closed)],
                "atrasado": [(ContactType.phone, ContactResult.contacted, "Se conversó sobre las actividades vencidas",
                              "Me comprometo a entregar esta semana", CaseStatus.in_progress),
                             (ContactType.email, ContactResult.no_answer, "Recordatorio de entregas pendientes", None, CaseStatus.open)],
                "inactivo": [(ContactType.phone, ContactResult.no_answer, "Llamada sin respuesta", None, CaseStatus.open),
                             (ContactType.whatsapp, ContactResult.no_answer, "Mensaje sin respuesta", None, CaseStatus.open),
                             (ContactType.email, ContactResult.no_answer, "Correo de alerta por inactividad", None, CaseStatus.open)],
                "sin_respuesta": [(ContactType.video, ContactResult.contacted, "Reunión de orientación", "Gracias por la orientación", CaseStatus.closed),
                                  (ContactType.phone, ContactResult.no_answer, "Llamada para revisar avance", None, CaseStatus.open),
                                  (ContactType.whatsapp, ContactResult.no_answer, "Mensaje de seguimiento", None, CaseStatus.open)],
                "rechazado": [(ContactType.in_person, ContactResult.contacted, "Revisión de evidencia rechazada",
                               "Corregiré el documento", CaseStatus.in_progress)],
                "parcial": [(ContactType.phone, ContactResult.rescheduled, "Se reprograma la llamada", None, CaseStatus.open)],
            }.get(kind, [])
            for n, (ctype, result, action, resp, cstatus) in enumerate(plans, start=1):
                when = now - timedelta(days=(len(plans) - n + 1) * 6)
                f = FollowUp(enrollment_id=e.id, number=n, tutor_id=tutor.id, contact_at=when, contact_type=ctype,
                             result=result, action_taken=action, observations=f"{action}. Avance revisado con el postulante.",
                             commitments="Entregar actividades pendientes antes de la fecha límite" if resp else None,
                             recommendations="Organizar un cronograma semanal de estudio",
                             next_action="Verificar entregas" if cstatus != CaseStatus.closed else None,
                             next_action_date=(when + timedelta(days=7)).date() if cstatus != CaseStatus.closed else None,
                             applicant_response=resp, response_at=when + timedelta(hours=5) if resp else None,
                             case_status=cstatus, created_at=when)
                db.add(f)
                db.flush()
                audit(db, when, tutor, "followup_created", "followup", f.id,
                      f"Seguimiento SEG-{e.id:04d}-{n:03d} por {CONTACT_LABELS[ctype.value]}: {RESULT_LABELS[result.value]}", e)
    db.commit()
    print(f"Datos de prueba cargados. Contraseña de todos los usuarios: {PASSWORD}")
    for u in db.scalars(select(User).order_by(User.role, User.id)):
        print(f"  {u.role.value:<12} {u.email}")
    db.close()


if __name__ == "__main__":
    run(reset="--reset" in sys.argv)
