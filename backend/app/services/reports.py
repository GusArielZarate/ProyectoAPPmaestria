"""Generación dinámica de reportes PDF (ReportLab) y Excel (openpyxl).

Cada reporte incluye un encabezado de origen: fecha/hora de generación, usuario que lo
generó, filtros aplicados y tablas de origen de los datos, además de un identificador
único que queda registrado en la bitácora de auditoría.
"""
import io
import uuid
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..config import get_settings
from ..models import User
from ..utils import utcnow

RISK_ES = {"low": "Bajo", "medium": "Medio", "high": "Alto"}
STATUS_ES = {"enrolled": "Inscrito", "in_progress": "En curso", "approved": "Aprobado", "failed": "No aprobado",
             "withdrawn": "Retirado"}
ACT_STATUS_ES = {"approved": "Aprobada", "submitted": "En revisión", "rejected": "Rechazada",
                 "not_submitted": "Sin entregar"}
EVID_ES = {"pending": "En revisión", "approved": "Aprobada", "rejected": "Rechazada"}
CONTACT_ES = {"phone": "Llamada telefónica", "email": "Correo electrónico", "whatsapp": "WhatsApp",
              "video": "Videoconferencia", "in_person": "Reunión presencial"}
RESULT_ES = {"contacted": "Contactado", "no_answer": "Sin respuesta", "rescheduled": "Reprogramado",
             "wrong_contact": "Datos de contacto erróneos"}
TYPE_ES = {"activity": "Actividad", "project": "Proyecto", "exam": "Examen"}
CASE_ES = {"open": "Abierto", "in_progress": "En gestión", "closed": "Cerrado"}
RISK_COLORS = {"low": colors.HexColor("#2e7d32"), "medium": colors.HexColor("#f9a825"),
               "high": colors.HexColor("#c62828")}

_styles = getSampleStyleSheet()
SMALL = ParagraphStyle("small", parent=_styles["Normal"], fontSize=7.5, leading=9)
NORMAL = ParagraphStyle("n", parent=_styles["Normal"], fontSize=9, leading=11)
H1 = ParagraphStyle("h1", parent=_styles["Heading1"], fontSize=15, spaceAfter=4)
H2 = ParagraphStyle("h2", parent=_styles["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=4)


class ReportMeta:
    def __init__(self, title: str, user: User, filters: dict, sources: str):
        self.id = uuid.uuid4().hex[:12].upper()
        self.title = title
        self.generated_at = utcnow()
        self.user = user
        self.filters = {k: v for k, v in filters.items() if v not in (None, "")}
        self.sources = sources

    def lines(self) -> list[str]:
        f = ", ".join(f"{k}={v}" for k, v in self.filters.items()) or "ninguno"
        return [f"Reporte N.º {self.id} · Generado el {self.generated_at:%d/%m/%Y %H:%M} UTC por "
                f"{self.user.full_name} ({self.user.role.value})",
                f"Origen de los datos: {get_settings().app_name} — {self.sources}. Filtros: {f}."]


def fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, datetime):
        return v.strftime("%d/%m/%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, float):
        return f"{v:.1f}"
    return str(v)


def _p(v, style=SMALL) -> Paragraph:
    return Paragraph(fmt(v).replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br/>"), style)


def _table(header: list[str], rows: list[list], widths=None, risk_col: int | None = None,
           risk_values: list[str] | None = None) -> Table:
    data = [[_p(h, ParagraphStyle("hdr", parent=SMALL, textColor=colors.white, fontName="Helvetica-Bold"))
             for h in header]] + [[_p(c) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3c6e")),
             ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5fa")])]
    if risk_col is not None and risk_values:
        for i, rv in enumerate(risk_values, start=1):
            if rv in RISK_COLORS:
                style.append(("BACKGROUND", (risk_col, i), (risk_col, i), RISK_COLORS[rv]))
                style.append(("FONTNAME", (risk_col, i), (risk_col, i), "Helvetica-Bold"))
    t.setStyle(TableStyle(style))
    return t


def _build_pdf(meta: ReportMeta, story: list, landscape_mode: bool = False) -> bytes:
    buf = io.BytesIO()
    size = landscape(A4) if landscape_mode else A4

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.grey)
        canvas.drawString(1.5 * cm, 1 * cm, f"{meta.title} · Reporte N.º {meta.id} · "
                                            f"{meta.generated_at:%d/%m/%Y %H:%M} UTC")
        canvas.drawRightString(size[0] - 1.5 * cm, 1 * cm, f"Página {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=size, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm,
                            bottomMargin=1.6 * cm, title=meta.title, author=get_settings().app_name)
    head = [Paragraph(get_settings().app_name, SMALL), Paragraph(meta.title, H1)]
    head += [Paragraph(line, SMALL) for line in meta.lines()] + [Spacer(1, 8)]
    doc.build(head + story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def _build_xlsx(meta: ReportMeta, sheets: list[tuple[str, list[str], list[list]]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for name, header, rows in sheets:
        ws = wb.create_sheet(name[:31])
        ws.append([meta.title])
        ws["A1"].font = Font(bold=True, size=13)
        for line in meta.lines():
            ws.append([line])
        ws.append([])
        ws.append(header)
        hrow = ws.max_row
        for c in ws[hrow]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1A3C6E")
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for r in rows:
            ws.append([v if isinstance(v, (int, float, datetime, date)) or v is None else str(v) for v in r])
        for i, h in enumerate(header, start=1):
            width = max([len(str(h))] + [len(fmt(r[i - 1])) for r in rows[:300]]) + 2
            ws.column_dimensions[get_column_letter(i)].width = min(max(width, 10), 50)
        for row in ws.iter_rows(min_row=hrow + 1):
            for c in row:
                if isinstance(c.value, datetime):
                    c.number_format = "dd/mm/yyyy hh:mm"
                elif isinstance(c.value, date):
                    c.number_format = "dd/mm/yyyy"
        ws.freeze_panes = ws.cell(row=hrow + 1, column=1)
        ws.auto_filter.ref = f"A{hrow}:{get_column_letter(len(header))}{ws.max_row}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# --------------------------------------------------------------------------- reporte individual
def applicant_pdf(meta: ReportMeta, e, p, history) -> bytes:
    a = e.applicant
    prof = a.profile
    story = [Paragraph("1. Datos personales", H2)]
    personal = [["Nombre", a.full_name, "Correo", a.email],
                ["Teléfono", a.phone, "Documento", prof.document_id if prof else None],
                ["Ciudad", prof.city if prof else None, "Título de grado", prof.undergraduate_degree if prof else None],
                ["Universidad", prof.university if prof else None, "Trabajo actual", prof.current_job if prof else None]]
    story.append(_kv_table(personal))
    story.append(Paragraph("2. Programa de maestría y estado actual", H2))
    story.append(_kv_table([
        ["Programa", e.call.program.name, "Convocatoria", e.call.name],
        ["Fecha de inscripción", e.enrolled_at, "Tutor asignado", e.tutor.full_name if e.tutor else "Sin asignar"],
        ["Estado actual", STATUS_ES[e.status.value], "Nivel de riesgo", RISK_ES[p.risk_level.value]],
        ["Nivel de cumplimiento (avance)", f"{p.progress_pct:.1f}%", "Actividades",
         f"{p.completed} aprobadas / {p.total} ({p.overdue} vencidas)"],
        ["Días para el próximo plazo", p.days_remaining, "Cumple requisitos de aprobación",
         "Sí" if p.meets_requirements else "No"],
    ]))
    story.append(Paragraph("Motivos del nivel de riesgo: " + "; ".join(p.risk_reasons), SMALL))

    story.append(Paragraph("3. Cursos asignados y actividades", H2))
    for c in p.courses:
        story.append(Paragraph(f"<b>{c.name}</b> — avance {c.progress_pct:.1f}%, nota {c.grade:.1f} "
                               f"(mínima {c.passing_score:.0f}) — {'Aprobado' if c.passed else 'Pendiente'}", NORMAL))
        rows = [[a_.title, TYPE_ES.get(a_.type, a_.type), f"{a_.weight:.0f}%", a_.due_date, ACT_STATUS_ES[a_.status], a_.score,
                 {"on_time": "A tiempo", "late": "Tardía", "overdue": "Vencida", "upcoming": "Por vencer"}[a_.compliance]]
                for a_ in c.activities]
        story.append(_table(["Actividad", "Tipo", "Peso", "Fecha límite", "Estado", "Nota", "Cumplimiento"], rows,
                            widths=[5.2 * cm, 1.8 * cm, 1.3 * cm, 2.6 * cm, 2.2 * cm, 1.3 * cm, 2.2 * cm]))
        story.append(Spacer(1, 6))

    story.append(Paragraph("4. Evidencias entregadas", H2))
    evs = sorted(e.evidences, key=lambda x: x.uploaded_at)
    story.append(_table(["Fecha de carga", "Actividad", "Archivo", "Estado", "Revisor", "Fecha revisión",
                         "Observaciones"],
                        [[x.uploaded_at, x.activity.title, x.original_filename, EVID_ES[x.status.value],
                          x.reviewer.full_name if x.reviewer else None, x.reviewed_at, x.observations] for x in evs]
                        or [["Sin evidencias registradas", "", "", "", "", "", ""]],
                        widths=[2.4 * cm, 3.2 * cm, 3.2 * cm, 1.8 * cm, 2.4 * cm, 2.4 * cm, 3.2 * cm]))

    story.append(Paragraph("5. Seguimientos realizados y observaciones", H2))
    story.append(_followup_table(e.followups) if e.followups else Paragraph("Sin seguimientos registrados.", SMALL))
    for f in e.followups:
        if f.observations or f.commitments or f.recommendations:
            story.append(Paragraph(f"<b>SEG-{f.enrollment_id:04d}-{f.number:03d}</b> · Observaciones: "
                                   f"{fmt(f.observations)} · Compromisos: {fmt(f.commitments)} · "
                                   f"Recomendaciones: {fmt(f.recommendations)}", SMALL))

    story.append(PageBreak())
    story.append(Paragraph("6. Historial de trazabilidad", H2))
    story.append(_table(["Fecha y hora", "Usuario", "Rol", "Acción", "Descripción"],
                        [[h.timestamp, h.actor_name, h.actor_role, h.action, h.description] for h in history],
                        widths=[2.6 * cm, 3.2 * cm, 1.8 * cm, 3.2 * cm, 7.2 * cm]))
    return _build_pdf(meta, story)


def _kv_table(rows):
    t = Table([[_p(r[0], ParagraphStyle("k", parent=SMALL, fontName="Helvetica-Bold")), _p(r[1]),
                _p(r[2], ParagraphStyle("k2", parent=SMALL, fontName="Helvetica-Bold")), _p(r[3])] for r in rows],
              colWidths=[3.6 * cm, 5.4 * cm, 3.6 * cm, 5.4 * cm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                           ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8eef7")),
                           ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#e8eef7"))]))
    return t


# --------------------------------------------------------------------------- matriz consolidada
MATRIX_HEADER = ["Postulante", "Correo", "Programa", "Convocatoria", "Fecha de inscripción", "% de avance",
                 "Días pendientes", "Tutor asignado", "N.º de seguimientos", "Estado", "Nivel de riesgo"]


def matrix_rows(summaries) -> list[list]:
    return [[s.applicant_name, s.applicant_email, s.program_name, s.call_name, s.enrolled_at, s.progress_pct,
             s.days_remaining, s.tutor_name or "Sin asignar", s.followups, STATUS_ES[s.status.value],
             RISK_ES[s.risk_level]] for s in summaries]


def matrix_pdf(meta: ReportMeta, summaries) -> bytes:
    rows = matrix_rows(summaries)
    pdf_rows = [[r[0], r[2], r[4], f"{r[5]:.1f}%", r[6], r[7], r[8], r[9], r[10]] for r in rows]
    t = _table(["Postulante", "Programa", "Inscripción", "% avance", "Días pend.", "Tutor", "Seguim.", "Estado",
                "Riesgo"], pdf_rows,
               widths=[4.5 * cm, 5 * cm, 2.6 * cm, 1.8 * cm, 1.7 * cm, 4 * cm, 1.6 * cm, 2.2 * cm, 1.8 * cm],
               risk_col=8, risk_values=[s.risk_level for s in summaries])
    resumen = Paragraph(f"Total de inscripciones: {len(rows)} · Riesgo alto: "
                        f"{sum(s.risk_level == 'high' for s in summaries)} · Riesgo medio: "
                        f"{sum(s.risk_level == 'medium' for s in summaries)} · Aprobados: "
                        f"{sum(s.status.value == 'approved' for s in summaries)}", NORMAL)
    return _build_pdf(meta, [resumen, Spacer(1, 6), t], landscape_mode=True)


def matrix_xlsx(meta: ReportMeta, summaries) -> bytes:
    return _build_xlsx(meta, [("Matriz de seguimiento", MATRIX_HEADER, matrix_rows(summaries))])


# --------------------------------------------------------------------------- trazabilidad
TRACE_HEADER = ["N.º de seguimiento", "Fecha", "Postulante", "Responsable", "Tipo de contacto", "Acción realizada",
                "Resultado", "Respuesta del postulante", "Próxima acción", "Estado final"]


def trace_rows(followups) -> list[list]:
    return [[f"SEG-{f.enrollment_id:04d}-{f.number:03d}", f.contact_at, f.enrollment.applicant.full_name,
             f.tutor.full_name if f.tutor else None, CONTACT_ES[f.contact_type.value],
             f.action_taken or f.observations, RESULT_ES[f.result.value], f.applicant_response,
             f.next_action + (f" ({fmt(f.next_action_date)})" if f.next_action_date else "") if f.next_action else None,
             CASE_ES[f.case_status.value]] for f in followups]


def _followup_table(followups):
    rows = trace_rows(sorted(followups, key=lambda f: f.number))
    return _table(["N.º", "Fecha", "Responsable", "Contacto", "Acción", "Resultado", "Respuesta", "Próxima acción",
                   "Estado"], [[r[0], r[1], r[3], r[4], r[5], r[6], r[7], r[8], r[9]] for r in rows],
                  widths=[2.1 * cm, 1.9 * cm, 2 * cm, 1.8 * cm, 2.6 * cm, 1.6 * cm, 2.2 * cm, 2.2 * cm, 1.6 * cm])


def trace_pdf(meta: ReportMeta, followups, audit_rows) -> bytes:
    rows = trace_rows(followups)
    story = [Paragraph(f"Seguimientos registrados: {len(rows)}", NORMAL), Spacer(1, 4),
             _table(TRACE_HEADER, rows, widths=[2.6 * cm, 2.4 * cm, 3.2 * cm, 3 * cm, 2.6 * cm, 4.2 * cm, 2.2 * cm,
                                                 3.6 * cm, 3.2 * cm, 1.8 * cm])]
    if audit_rows is not None:
        story += [PageBreak(), Paragraph("Bitácora de acciones relacionadas", H2),
                  _table(["Fecha y hora", "Usuario", "Rol", "Acción", "Descripción"],
                         [[h.timestamp, h.actor_name, h.actor_role, h.action, h.description] for h in audit_rows],
                         widths=[3 * cm, 4 * cm, 2.2 * cm, 4 * cm, 13.5 * cm])]
    return _build_pdf(meta, story, landscape_mode=True)


def trace_xlsx(meta: ReportMeta, followups, audit_rows) -> bytes:
    sheets = [("Trazabilidad", TRACE_HEADER, trace_rows(followups))]
    if audit_rows is not None:
        sheets.append(("Bitácora", ["Fecha y hora", "Usuario", "Rol", "Acción", "Entidad", "ID entidad",
                                    "Descripción", "IP"],
                       [[h.timestamp, h.actor_name, h.actor_role, h.action, h.entity_type, h.entity_id,
                         h.description, h.ip_address] for h in audit_rows]))
    return _build_xlsx(meta, sheets)
