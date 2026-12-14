import { Component, computed, inject, input, signal } from '@angular/core';
import { FormBuilder, Validators } from '@angular/forms';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ApiService } from '../core/api';
import { AuthService } from '../core/auth';
import {
  ACTIVITY_STATUS, ACTIVITY_TYPE, CASE_STATUS, COMPLIANCE, CONTACT_RESULT, CONTACT_TYPE, ENROLLMENT_STATUS,
  EVIDENCE_STATUS, ROLE, entries,
} from '../core/labels';
import { ActivityProgress, AuditEntry, EnrollmentDetail, Evidence, FollowUp } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-enrollment-detail',
  imports: [UI],
  template: `
  @if (d(); as d) {
    <div class="row-between wrap">
      <div><h1>{{ d.applicant.full_name }}</h1>
        <p class="muted">{{ d.summary.program_name }} · {{ d.call.name }} · Tutor: {{ d.summary.tutor_name ?? 'sin asignar' }}</p></div>
      <div class="actions-left">
        <app-risk [level]="d.progress.risk_level" [reasons]="d.progress.risk_reasons" />
        <button mat-stroked-button (click)="api.download('/reports/applicant/' + d.summary.id, {}, 'reporte.pdf')">
          <mat-icon>picture_as_pdf</mat-icon>Reporte PDF</button>
        @if (isStaff()) {
          <button mat-stroked-button (click)="api.download('/reports/traceability', { enrollment_id: d.summary.id, format: 'xlsx' }, 'trazabilidad.xlsx')">
            <mat-icon>table_view</mat-icon>Trazabilidad</button>
        }
      </div>
    </div>

    <div class="kpis">
      <mat-card class="kpi"><span class="tile"><mat-icon>trending_up</mat-icon></span><div><div class="kpi-value">{{ d.progress.progress_pct | number:'1.0-1' }}%</div>
        <div class="kpi-label">Avance (esperado {{ d.progress.expected_pct | number:'1.0-0' }}%)</div></div></mat-card>
      <mat-card class="kpi"><span class="tile"><mat-icon>task_alt</mat-icon></span><div><div class="kpi-value">{{ d.progress.completed }}/{{ d.progress.total }}</div>
        <div class="kpi-label">Actividades aprobadas</div></div></mat-card>
      <mat-card class="kpi" [class.kpi-critical]="d.progress.overdue"><span class="tile"><mat-icon>event_busy</mat-icon></span><div>
        <div class="kpi-value">{{ d.progress.overdue }}</div><div class="kpi-label">Actividades vencidas</div></div></mat-card>
      <mat-card class="kpi"><span class="tile"><mat-icon>schedule</mat-icon></span><div><div class="kpi-value">{{ d.progress.days_remaining ?? '—' }}</div>
        <div class="kpi-label">Días para el próximo plazo</div></div></mat-card>
      <mat-card class="kpi"><span class="tile"><mat-icon>flag</mat-icon></span><div><div class="kpi-value small-value"><app-status [value]="d.summary.status" [map]="L.enr" /></div>
        <div class="kpi-label">Estado · {{ d.progress.meets_requirements ? 'cumple requisitos' : 'requisitos pendientes' }}</div></div></mat-card>
    </div>

    <mat-tab-group animationDuration="0" [selectedIndex]="tab()" (selectedIndexChange)="tab.set($event)">
      <mat-tab label="Resumen">
        <div class="grid-2 tab-pad">
          <mat-card class="pad"><h3>Información del postulante</h3>
            <dl class="kv">
              <dt>Correo</dt><dd>{{ d.applicant.email }}</dd><dt>Teléfono</dt><dd>{{ d.applicant.phone ?? '—' }}</dd>
              <dt>Documento</dt><dd>{{ d.applicant.profile?.document_id ?? '—' }}</dd><dt>Ciudad</dt><dd>{{ d.applicant.profile?.city ?? '—' }}</dd>
              <dt>Título</dt><dd>{{ d.applicant.profile?.undergraduate_degree ?? '—' }}</dd>
              <dt>Universidad</dt><dd>{{ d.applicant.profile?.university ?? '—' }}</dd>
              <dt>Último acceso</dt><dd>{{ d.applicant.last_login_at | fecha }}</dd>
              <dt>Última actividad</dt><dd>{{ d.progress.last_activity_at | fecha }} ({{ d.progress.inactivity_days }} días)</dd>
            </dl></mat-card>
          <mat-card class="pad"><h3>Programa y nivel de riesgo</h3>
            <dl class="kv"><dt>Inscripción</dt><dd>{{ d.summary.enrolled_at | fecha }}</dd>
              <dt>Convocatoria</dt><dd>{{ d.call.start_date | fecha }} – {{ d.call.end_date | fecha }}</dd>
              <dt>Requisitos</dt><dd>{{ d.call.requirements ?? '—' }} (avance mínimo {{ d.call.min_completion_pct }}%)</dd>
              <dt>Seguimientos sin respuesta</dt><dd>{{ d.progress.unanswered_followups }}</dd></dl>
            <h4>Motivos de la clasificación</h4>
            <ul>@for (r of d.progress.risk_reasons; track r) { <li>{{ r }}</li> }</ul>
            @if (d.can_manage && auth.role() !== 'tutor') {
              <mat-divider /><h4>Cambiar estado de la inscripción</h4>
              <div class="filters">
                <mat-form-field><mat-label>Nuevo estado</mat-label><mat-select [(ngModel)]="newStatus">
                  @for (s of statuses; track s.value) { <mat-option [value]="s.value">{{ s.label }}</mat-option> }</mat-select></mat-form-field>
                <mat-form-field><mat-label>Motivo</mat-label><input matInput [(ngModel)]="statusReason"></mat-form-field>
                <button mat-stroked-button [disabled]="!newStatus" (click)="changeStatus()">Aplicar</button>
              </div>
            }
          </mat-card>
        </div>
      </mat-tab>

      <mat-tab label="Cursos y actividades">
        <div class="tab-pad">
          @for (c of d.progress.courses; track c.id) {
            <mat-card class="pad mb">
              <div class="row-between wrap"><h3>{{ c.name }}</h3>
                <span>Avance {{ c.progress_pct | number:'1.0-1' }}% · Nota {{ c.grade | number:'1.0-1' }} / mínima {{ c.passing_score }}
                  · <strong [class.text-good]="c.passed">{{ c.passed ? 'Aprobado' : 'En curso' }}</strong></span></div>
              <mat-progress-bar mode="determinate" [value]="c.progress_pct" />
              <div class="table-wrap"><table class="data-table">
                <thead><tr><th>Actividad</th><th>Tipo</th><th>Peso</th><th>Fecha límite</th><th>Días</th><th>Estado</th><th>Nota</th><th>Cumplimiento</th>
                  @if (isApplicant()) { <th>Entrega</th> }</tr></thead>
                <tbody>@for (a of c.activities; track a.id) {
                  <tr [class.row-overdue]="a.overdue">
                    <td>{{ a.title }} @if (!a.is_mandatory) { <span class="small muted">(opcional)</span> }</td>
                    <td>{{ a.type | label:L.type }}</td><td>{{ a.weight }}%</td><td>{{ a.due_date | fecha }}</td>
                    <td>{{ a.status === 'approved' ? '—' : a.days_left }}</td>
                    <td><app-status [value]="a.status" [map]="L.act" /></td><td>{{ a.score ?? '—' }}</td>
                    <td>{{ a.compliance | label:L.comp }}</td>
                    @if (isApplicant()) {
                      <td>@if (canUpload(a)) {
                        <button mat-stroked-button (click)="uploadFor.set(a)"><mat-icon>upload</mat-icon>Cargar</button> }</td>
                    }
                  </tr>
                  @if (uploadFor()?.id === a.id) {
                    <tr><td colspan="9"><div class="upload-box">
                      <input type="file" #file accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip,.png,.jpg,.jpeg">
                      <mat-form-field class="grow"><mat-label>Comentario (opcional)</mat-label><input matInput #comment></mat-form-field>
                      <button mat-flat-button (click)="upload(a, file.files, comment.value)" [disabled]="busy()">Enviar evidencia</button>
                      <button mat-button (click)="uploadFor.set(null)">Cancelar</button>
                      <span class="small muted">PDF, Office, ZIP o imagen · máx. 10 MB</span>
                    </div></td></tr>
                  }
                }</tbody>
              </table></div>
            </mat-card>
          }
        </div>
      </mat-tab>

      <mat-tab label="Evidencias ({{ d.evidences.length }})">
        <div class="tab-pad">
          @for (ev of d.evidences; track ev.id) {
            <mat-card class="pad mb">
              <div class="row-between wrap">
                <div><strong>{{ ev.activity_title }}</strong> <span class="muted">· {{ ev.course_name }}</span>
                  <div class="small">Archivo: <a href="javascript:void(0)" (click)="downloadEvidence(ev)">{{ ev.original_filename }}</a>
                    ({{ ev.size_bytes / 1024 | number:'1.0-0' }} KB) · Cargado {{ ev.uploaded_at | fecha }}</div>
                  @if (ev.applicant_comment) { <div class="small">Comentario: {{ ev.applicant_comment }}</div> }
                  @if (ev.reviewed_at) { <div class="small">Revisado por {{ ev.reviewer_name }} el {{ ev.reviewed_at | fecha }}
                    @if (ev.score !== null) { · Nota {{ ev.score }} } @if (ev.observations) { · Observaciones: {{ ev.observations }} }</div> }
                </div>
                <app-status [value]="ev.status" [map]="L.ev" />
              </div>
              @if (ev.status === 'pending' && d.can_manage) {
                <div class="filters review">
                  <mat-form-field><mat-label>Nota (0-100)</mat-label><input matInput type="number" min="0" max="100" #score></mat-form-field>
                  <mat-form-field class="grow"><mat-label>Observaciones (obligatorias al rechazar)</mat-label><input matInput #obs></mat-form-field>
                  <button mat-flat-button class="btn-good" (click)="review(ev, 'approved', score.value, obs.value)"><mat-icon>check</mat-icon>Aprobar</button>
                  <button mat-flat-button class="btn-critical" (click)="review(ev, 'rejected', '', obs.value)"><mat-icon>close</mat-icon>Rechazar</button>
                </div>
              }
            </mat-card>
          } @empty { <p>Sin evidencias registradas.</p> }
        </div>
      </mat-tab>

      <mat-tab label="Seguimientos ({{ d.followups.length }})">
        <div class="tab-pad">
          @if (d.can_manage) {
            <mat-expansion-panel class="mb">
              <mat-expansion-panel-header><mat-panel-title><mat-icon>add</mat-icon>&nbsp;Registrar seguimiento</mat-panel-title></mat-expansion-panel-header>
              <form [formGroup]="fu" (ngSubmit)="saveFollowup()" class="form-grid">
                <mat-form-field><mat-label>Fecha y hora del contacto</mat-label><input matInput type="datetime-local" formControlName="contact_at"></mat-form-field>
                <mat-form-field><mat-label>Tipo de contacto</mat-label><mat-select formControlName="contact_type">
                  @for (t of contactTypes; track t.value) { <mat-option [value]="t.value">{{ t.label }}</mat-option> }</mat-select></mat-form-field>
                <mat-form-field><mat-label>Resultado del contacto</mat-label><mat-select formControlName="result">
                  @for (t of results; track t.value) { <mat-option [value]="t.value">{{ t.label }}</mat-option> }</mat-select></mat-form-field>
                <mat-form-field class="span-3"><mat-label>Acción realizada</mat-label><input matInput formControlName="action_taken"></mat-form-field>
                <mat-form-field class="span-3"><mat-label>Observaciones</mat-label><textarea matInput rows="2" formControlName="observations"></textarea></mat-form-field>
                <mat-form-field class="span-2"><mat-label>Compromisos adquiridos</mat-label><input matInput formControlName="commitments"></mat-form-field>
                <mat-form-field><mat-label>Recomendaciones</mat-label><input matInput formControlName="recommendations"></mat-form-field>
                <mat-form-field class="span-2"><mat-label>Próxima acción</mat-label><input matInput formControlName="next_action"></mat-form-field>
                <mat-form-field><mat-label>Fecha próxima acción</mat-label><input matInput type="date" formControlName="next_action_date"></mat-form-field>
                <mat-form-field class="span-2"><mat-label>Respuesta del postulante</mat-label><input matInput formControlName="applicant_response"></mat-form-field>
                <mat-form-field><mat-label>Estado del caso</mat-label><mat-select formControlName="case_status">
                  @for (t of caseStatuses; track t.value) { <mat-option [value]="t.value">{{ t.label }}</mat-option> }</mat-select></mat-form-field>
                <div class="span-3"><label class="small">Evidencia asociada (opcional): </label><input type="file" #fuFile></div>
                <div class="actions span-3"><button mat-flat-button [disabled]="fu.invalid || busy()" (click)="pendingFile = fuFile.files?.[0] ?? null">Guardar seguimiento</button></div>
              </form>
            </mat-expansion-panel>
          }
          @for (f of d.followups; track f.id) {
            <mat-card class="pad mb">
              <div class="row-between wrap"><strong>{{ f.code }} · {{ f.contact_type | label:L.contact }}</strong>
                <span><app-status [value]="f.case_status" [map]="L.case" /></span></div>
              <div class="small muted">{{ f.contact_at | fecha }} · Responsable: {{ f.tutor_name }} · Resultado: {{ f.result | label:L.result }}</div>
              <dl class="kv compact">
                @if (f.action_taken) { <dt>Acción</dt><dd>{{ f.action_taken }}</dd> }
                @if (f.observations) { <dt>Observaciones</dt><dd>{{ f.observations }}</dd> }
                @if (f.commitments) { <dt>Compromisos</dt><dd>{{ f.commitments }}</dd> }
                @if (f.recommendations) { <dt>Recomendaciones</dt><dd>{{ f.recommendations }}</dd> }
                @if (f.next_action) { <dt>Próxima acción</dt><dd>{{ f.next_action }} ({{ f.next_action_date | fecha }})</dd> }
                <dt>Respuesta del postulante</dt><dd>{{ f.applicant_response ?? 'Sin respuesta' }} @if (f.response_at) { · {{ f.response_at | fecha }} }</dd>
                @if (f.evidence_filename) { <dt>Evidencia</dt><dd>
                  @if (isStaff()) { <a href="javascript:void(0)" (click)="api.download('/followups/' + f.id + '/evidence', {}, f.evidence_filename!)">{{ f.evidence_filename }}</a> }
                  @else { {{ f.evidence_filename }} }</dd> }
              </dl>
              @if (isApplicant() && !f.applicant_response) {
                <div class="filters"><mat-form-field class="grow"><mat-label>Tu respuesta</mat-label><input matInput #resp></mat-form-field>
                  <button mat-flat-button (click)="respond(f, resp.value)">Responder</button></div>
              }
              @if (d.can_manage && f.case_status !== 'closed') {
                <div class="filters">
                  @if (!f.applicant_response) { <mat-form-field class="grow"><mat-label>Registrar respuesta del postulante</mat-label><input matInput #r2></mat-form-field>
                    <button mat-stroked-button (click)="patchFollowup(f, { applicant_response: r2.value })">Guardar respuesta</button> }
                  <button mat-stroked-button (click)="patchFollowup(f, { case_status: 'closed' })"><mat-icon>lock</mat-icon>Cerrar caso</button>
                </div>
              }
            </mat-card>
          } @empty { <p>Sin seguimientos registrados.</p> }
        </div>
      </mat-tab>

      <mat-tab label="Historial">
        <div class="tab-pad">
          <p class="muted">Historial cronológico generado automáticamente por el sistema (bitácora de auditoría).</p>
          <ol class="timeline">
            @for (h of history(); track h.id) {
              <li><span class="t-date">{{ h.timestamp | fecha }}</span>
                <span class="t-actor">{{ h.actor_name }} <span class="muted">({{ h.actor_role | label:L.role }})</span></span>
                <span class="t-desc">{{ h.description }}</span></li>
            }
          </ol>
        </div>
      </mat-tab>
    </mat-tab-group>
  }`,
})
export class EnrollmentDetailPage {
  api = inject(ApiService);
  auth = inject(AuthService);
  private snack = inject(MatSnackBar);
  id = input.required<string>();
  d = signal<EnrollmentDetail | null>(null);
  history = signal<AuditEntry[]>([]);
  tab = signal(0);
  busy = signal(false);
  uploadFor = signal<ActivityProgress | null>(null);
  isApplicant = computed(() => this.auth.role() === 'applicant');
  isStaff = computed(() => !this.isApplicant());
  newStatus: string | null = null;
  statusReason = '';
  pendingFile: File | null = null;
  L = { enr: ENROLLMENT_STATUS, act: ACTIVITY_STATUS, type: ACTIVITY_TYPE, comp: COMPLIANCE, ev: EVIDENCE_STATUS,
        contact: CONTACT_TYPE, result: CONTACT_RESULT, case: CASE_STATUS, role: ROLE };
  statuses = entries(ENROLLMENT_STATUS);
  contactTypes = entries(CONTACT_TYPE);
  results = entries(CONTACT_RESULT);
  caseStatuses = entries(CASE_STATUS);

  fu = inject(FormBuilder).group({
    contact_at: [''], contact_type: ['phone', Validators.required], result: ['contacted', Validators.required],
    action_taken: [''], observations: [''], commitments: [''], recommendations: [''], next_action: [''],
    next_action_date: [''], applicant_response: [''], case_status: ['open'],
  });

  ngOnInit() { this.load(); }

  load() {
    this.api.get<EnrollmentDetail>(`/enrollments/${this.id()}`).subscribe(d => this.d.set(d));
    this.api.get<AuditEntry[]>(`/enrollments/${this.id()}/history`).subscribe(h => this.history.set(h));
  }

  canUpload(a: ActivityProgress) {
    const st = this.d()?.summary.status;
    return (st === 'enrolled' || st === 'in_progress') && (a.status === 'not_submitted' || a.status === 'rejected');
  }

  upload(a: ActivityProgress, files: FileList | null, comment: string) {
    const file = files?.[0];
    if (!file) { this.snack.open('Seleccione un archivo', 'OK', { duration: 3000 }); return; }
    if (file.size > 10 * 1024 * 1024) { this.snack.open('El archivo supera 10 MB', 'OK', { duration: 4000 }); return; }
    const fd = new FormData();
    fd.append('activity_id', String(a.id));
    fd.append('file', file);
    if (comment) fd.append('comment', comment);
    this.busy.set(true);
    this.api.post(`/enrollments/${this.id()}/evidences`, fd).subscribe({
      next: () => { this.snack.open('Evidencia cargada. Recibirás un correo de confirmación.', 'OK', { duration: 4000 });
        this.uploadFor.set(null); this.busy.set(false); this.load(); },
      error: () => this.busy.set(false),
    });
  }

  downloadEvidence(ev: Evidence) { this.api.download(`/evidences/${ev.id}/download`, {}, ev.original_filename); }

  review(ev: Evidence, status: string, score: string, observations: string) {
    this.api.post(`/evidences/${ev.id}/review`, { status, score: score === '' ? null : Number(score), observations: observations || null })
      .subscribe(() => { this.snack.open(status === 'approved' ? 'Evidencia aprobada' : 'Evidencia rechazada', 'OK', { duration: 3000 }); this.load(); });
  }

  saveFollowup() {
    const v = this.fu.getRawValue();
    const body: Record<string, unknown> = {};
    Object.entries(v).forEach(([k, val]) => { if (val !== '' && val !== null) body[k] = val; });
    if (v.contact_at) body['contact_at'] = new Date(v.contact_at).toISOString().slice(0, 19);
    this.busy.set(true);
    this.api.post<FollowUp>(`/enrollments/${this.id()}/followups`, body).subscribe({
      next: f => {
        const done = () => { this.snack.open(`Seguimiento ${f.code} registrado`, 'OK', { duration: 3000 });
          this.fu.reset({ contact_type: 'phone', result: 'contacted', case_status: 'open' }); this.busy.set(false); this.load(); };
        if (this.pendingFile) {
          const fd = new FormData(); fd.append('file', this.pendingFile); this.pendingFile = null;
          this.api.post(`/followups/${f.id}/evidence`, fd).subscribe({ next: done, error: done });
        } else done();
      },
      error: () => this.busy.set(false),
    });
  }

  respond(f: FollowUp, text: string) {
    if (!text.trim()) return;
    this.api.post(`/followups/${f.id}/respond`, { applicant_response: text }).subscribe(() => this.load());
  }

  patchFollowup(f: FollowUp, body: Record<string, unknown>) {
    this.api.patch(`/followups/${f.id}`, body).subscribe(() => this.load());
  }

  changeStatus() {
    this.api.patch(`/enrollments/${this.id()}`, { status: this.newStatus, reason: this.statusReason || null }).subscribe(() => {
      this.snack.open('Estado actualizado', 'OK', { duration: 3000 }); this.newStatus = null; this.statusReason = ''; this.load();
    });
  }
}
