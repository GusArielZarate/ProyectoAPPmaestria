import { Component, computed, inject, signal } from '@angular/core';
import { ApiService } from '../core/api';
import { AuthService } from '../core/auth';
import { ChartComponent, STATUS, Series } from '../core/chart';
import { COMPLIANCE, ENROLLMENT_STATUS, RISK } from '../core/labels';
import { Dashboard, EnrollmentSummary, Program } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-home',
  imports: [UI, ChartComponent],
  template: `
  @if (auth.role() === 'applicant') {
    <h1>Hola, {{ auth.user()?.full_name }}</h1>
    @if (mine().length === 0) {
      <mat-card class="pad"><p>Aún no estás inscrito en ningún programa.</p>
        <a mat-flat-button routerLink="/perfil">Completar perfil e inscribirme</a></mat-card>
    }
    <div class="cards">
      @for (e of mine(); track e.id) {
        <mat-card class="pad">
          <h2>{{ e.program_name }}</h2>
          <p class="muted">{{ e.call_name }} · Tutor: {{ e.tutor_name ?? 'por asignar' }}</p>
          <div class="row-between"><span>Avance</span><strong>{{ e.progress_pct | number:'1.0-1' }}%</strong></div>
          <mat-progress-bar mode="determinate" [value]="e.progress_pct" />
          <p>Estado: <app-status [value]="e.status" [map]="statusMap" /> · Pendientes: {{ e.pending }}
            @if (e.overdue) { · <strong class="text-critical">{{ e.overdue }} vencida(s)</strong> }</p>
          @if (e.days_remaining !== null) { <p>Próximo plazo en <strong>{{ e.days_remaining }}</strong> día(s)</p> }
          <a mat-flat-button [routerLink]="['/inscripciones', e.id]">Ver mis cursos y actividades</a>
        </mat-card>
      }
    </div>
  } @else if (data(); as d) {
    <div class="row-between wrap">
      <h1>Dashboard {{ auth.role() === 'tutor' ? '· mis postulantes' : 'ejecutivo' }}</h1>
      <div class="filters">
        @if (auth.role() !== 'tutor') {
          <mat-form-field><mat-label>Programa</mat-label>
            <mat-select [ngModel]="programId()" (ngModelChange)="programId.set($event); load()">
              <mat-option [value]="null">Todos</mat-option>
              @for (p of programs(); track p.id) { <mat-option [value]="p.id">{{ p.name }}</mat-option> }
            </mat-select></mat-form-field>
        }
        <button mat-stroked-button (click)="load()"><mat-icon>refresh</mat-icon>Actualizar</button>
      </div>
    </div>
    <p class="muted page-note"><mat-icon>bolt</mat-icon>Indicadores calculados en vivo desde la base de datos · {{ d.generated_at | fecha }}</p>
    <div class="kpis">
      @for (k of kpis; track k.key) {
        <mat-card class="kpi" [class]="(k.cls ?? '') + ($first ? ' kpi-featured' : '')">
          <span class="tile"><mat-icon>{{ k.icon }}</mat-icon></span>
          <div><div class="kpi-value">{{ d.kpis[k.key] }}{{ k.suffix ?? '' }}</div><div class="kpi-label">{{ k.label }}</div></div>
        </mat-card>
      }
    </div>
    <div class="grid-2">
      <mat-card class="pad"><h3><span class="tile"><mat-icon>traffic</mat-icon></span>Clasificación por nivel de riesgo</h3>
        <app-chart title="Riesgo" [labels]="riskChart().labels" [series]="riskChart().series" /></mat-card>
      <mat-card class="pad"><h3><span class="tile"><mat-icon>school</mat-icon></span>Postulantes por programa</h3>
        <app-chart title="Programas" [horizontal]="true" [labels]="programChart().labels" [series]="programChart().series" /></mat-card>
      <mat-card class="pad"><h3><span class="tile"><mat-icon>trending_up</mat-icon></span>Estado de avance de los postulantes</h3>
        <app-chart title="Avance" [labels]="bucketChart().labels" [series]="bucketChart().series" /></mat-card>
      <mat-card class="pad"><h3><span class="tile"><mat-icon>task_alt</mat-icon></span>Actividades completadas y pendientes</h3>
        <app-chart title="Actividades" [labels]="actChart().labels" [series]="actChart().series" /></mat-card>
      <mat-card class="pad"><h3><span class="tile"><mat-icon>event_available</mat-icon></span>Cumplimiento de fechas</h3>
        <app-chart title="Cumplimiento" [labels]="complianceChart().labels" [series]="complianceChart().series" /></mat-card>
      <mat-card class="pad"><h3><span class="tile"><mat-icon>support_agent</mat-icon></span>Seguimientos realizados por tutor</h3>
        <app-chart title="Seguimientos" [horizontal]="true" [labels]="tutorChart().labels" [series]="tutorChart().series" /></mat-card>
    </div>
    <mat-card class="pad">
      <h3><span class="tile"><mat-icon>warning</mat-icon></span>Postulantes en riesgo</h3>
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>Postulante</th><th>Programa</th><th>Tutor</th><th>Avance</th><th>Días al plazo</th><th>Riesgo</th><th>Motivos</th></tr></thead>
        <tbody>
          @for (r of d.at_risk; track r.enrollment_id) {
            <tr><td><a [routerLink]="['/inscripciones', r.enrollment_id]">{{ r.applicant_name }}</a></td><td>{{ r.program_name }}</td>
              <td>{{ r.tutor_name ?? '—' }}</td><td>{{ r.progress_pct | number:'1.0-1' }}%</td><td>{{ r.days_remaining ?? '—' }}</td>
              <td><app-risk [level]="r.risk_level" [reasons]="r.risk_reasons" /></td><td class="small">{{ r.risk_reasons.join('; ') }}</td></tr>
          } @empty { <tr><td colspan="7">No hay postulantes en riesgo.</td></tr> }
        </tbody>
      </table></div>
    </mat-card>
  }`,
})
export class HomePage {
  auth = inject(AuthService);
  private api = inject(ApiService);
  data = signal<Dashboard | null>(null);
  mine = signal<EnrollmentSummary[]>([]);
  programs = signal<Program[]>([]);
  programId = signal<number | null>(null);
  statusMap = ENROLLMENT_STATUS;

  kpis: { key: string; label: string; icon: string; suffix?: string; cls?: string }[] = [
    { key: 'total_applicants', label: 'Total de postulantes', icon: 'groups' },
    { key: 'active_courses', label: 'Cursos activos', icon: 'menu_book' },
    { key: 'approved_applicants', label: 'Postulantes aprobados', icon: 'verified', cls: 'kpi-good' },
    { key: 'at_risk_applicants', label: 'Postulantes en riesgo (medio + alto)', icon: 'warning', cls: 'kpi-critical' },
    { key: 'compliance_pct', label: 'Cumplimiento de plazos', icon: 'event_available', suffix: '%' },
    { key: 'average_progress_pct', label: 'Avance promedio', icon: 'trending_up', suffix: '%' },
    { key: 'pending_activities', label: 'Actividades pendientes', icon: 'pending_actions' },
    { key: 'followups_done', label: 'Seguimientos realizados', icon: 'support_agent' },
    { key: 'followups_unanswered', label: 'Seguimientos sin respuesta', icon: 'phone_missed', cls: 'kpi-warning' },
  ];

  programChart = computed(() => this.chart('by_program'));
  bucketChart = computed(() => this.chart('progress_buckets'));
  riskChart = computed(() => this.fixed('risk', RISK, [STATUS.good, STATUS.warning, STATUS.critical], 'Postulantes'));
  actChart = computed(() => this.fixed('activities', { completed: 'Completadas', pending: 'Pendientes a tiempo', overdue: 'Vencidas' },
    [STATUS.good, STATUS.warning, STATUS.critical], 'Actividades'));
  complianceChart = computed(() => this.fixed('compliance', COMPLIANCE,
    [STATUS.good, STATUS.serious, STATUS.critical, STATUS.neutral], 'Actividades'));
  tutorChart = computed(() => {
    const items = this.data()?.charts['followups_by_tutor'] ?? [];
    return { labels: items.map(i => i.label), series: [
      { label: 'Realizados', data: items.map(i => i.value) },
      { label: 'Sin respuesta', data: items.map(i => i.unanswered ?? 0) }] as Series[] };
  });

  constructor() {
    if (this.auth.role() === 'applicant') {
      this.api.get<EnrollmentSummary[]>('/enrollments').subscribe(r => this.mine.set(r));
    } else {
      this.api.get<Program[]>('/programs').subscribe(p => this.programs.set(p));
      this.load();
    }
  }

  load() { this.api.get<Dashboard>('/dashboard', { program_id: this.programId() }).subscribe(d => this.data.set(d)); }

  chart(key: string) {
    const items = this.data()?.charts[key] ?? [];
    return { labels: items.map(i => i.label), series: [{ label: 'Postulantes', data: items.map(i => i.value) }] as Series[] };
  }

  private fixed(key: string, labels: Record<string, string>, colors: string[], name: string) {
    const items = this.data()?.charts[key] ?? [];
    return { labels: items.map(i => labels[i.label] ?? i.label),
             series: [{ label: name, data: items.map(i => i.value), colors }] as Series[] };
  }
}
