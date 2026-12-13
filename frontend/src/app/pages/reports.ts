import { Component, inject, signal } from '@angular/core';
import { ApiService } from '../core/api';
import { AuthService } from '../core/auth';
import { ENROLLMENT_STATUS, RISK, entries } from '../core/labels';
import { EnrollmentSummary, Page, Program, User } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-reports',
  imports: [UI],
  template: `
  <h1>Reportes y exportación</h1>
  <p class="muted">Todos los reportes se generan en el momento desde la base de datos e incluyen un número de reporte,
    fecha, usuario y origen de los datos. Cada generación queda registrada en la bitácora.</p>
  <div class="grid-2">
    <mat-card class="pad"><h3><mat-icon>table_view</mat-icon> Matriz consolidada de seguimiento</h3>
      <div class="filters">
        <mat-form-field><mat-label>Programa</mat-label><mat-select [(ngModel)]="m.program_id">
          <mat-option [value]="null">Todos</mat-option>@for (p of programs(); track p.id) { <mat-option [value]="p.id">{{ p.name }}</mat-option> }</mat-select></mat-form-field>
        <mat-form-field><mat-label>Riesgo</mat-label><mat-select [(ngModel)]="m.risk">
          <mat-option [value]="null">Todos</mat-option>@for (r of risks; track r.value) { <mat-option [value]="r.value">{{ r.label }}</mat-option> }</mat-select></mat-form-field>
        <mat-form-field><mat-label>Estado</mat-label><mat-select [(ngModel)]="m.status">
          <mat-option [value]="null">Todos</mat-option>@for (r of statuses; track r.value) { <mat-option [value]="r.value">{{ r.label }}</mat-option> }</mat-select></mat-form-field>
      </div>
      <button mat-flat-button (click)="dl('/reports/matrix', m, 'xlsx')"><mat-icon>download</mat-icon>Excel</button>&nbsp;
      <button mat-stroked-button (click)="dl('/reports/matrix', m, 'pdf')"><mat-icon>picture_as_pdf</mat-icon>PDF</button>
    </mat-card>
    <mat-card class="pad"><h3><mat-icon>timeline</mat-icon> Informe de trazabilidad</h3>
      <div class="filters">
        <mat-form-field><mat-label>Postulante</mat-label><mat-select [(ngModel)]="t.enrollment_id">
          <mat-option [value]="null">Todos</mat-option>@for (e of enrollments(); track e.id) { <mat-option [value]="e.id">{{ e.applicant_name }} · {{ e.program_name }}</mat-option> }</mat-select></mat-form-field>
        @if (auth.role() !== 'tutor') {
          <mat-form-field><mat-label>Tutor</mat-label><mat-select [(ngModel)]="t.tutor_id">
            <mat-option [value]="null">Todos</mat-option>@for (u of tutors(); track u.id) { <mat-option [value]="u.id">{{ u.full_name }}</mat-option> }</mat-select></mat-form-field>
        }
      </div>
      <button mat-flat-button (click)="dl('/reports/traceability', t, 'xlsx')"><mat-icon>download</mat-icon>Excel</button>&nbsp;
      <button mat-stroked-button (click)="dl('/reports/traceability', t, 'pdf')"><mat-icon>picture_as_pdf</mat-icon>PDF</button>
    </mat-card>
    <mat-card class="pad"><h3><mat-icon>person</mat-icon> Reporte individual del postulante (PDF)</h3>
      <div class="filters"><mat-form-field class="grow"><mat-label>Postulante</mat-label><mat-select [(ngModel)]="individual">
        @for (e of enrollments(); track e.id) { <mat-option [value]="e.id">{{ e.applicant_name }} · {{ e.program_name }}</mat-option> }</mat-select></mat-form-field></div>
      <button mat-flat-button [disabled]="!individual" (click)="api.download('/reports/applicant/' + individual, {}, 'reporte.pdf')">
        <mat-icon>picture_as_pdf</mat-icon>Generar PDF</button>
    </mat-card>
    @if (auth.role() === 'admin') {
      <mat-card class="pad"><h3><mat-icon>history</mat-icon> Bitácora de auditoría completa</h3>
        <button mat-flat-button (click)="dl('/reports/audit', {}, 'xlsx')"><mat-icon>download</mat-icon>Excel</button>&nbsp;
        <button mat-stroked-button (click)="dl('/reports/audit', {}, 'pdf')"><mat-icon>picture_as_pdf</mat-icon>PDF</button>
      </mat-card>
    }
  </div>`,
})
export class ReportsPage {
  api = inject(ApiService);
  auth = inject(AuthService);
  programs = signal<Program[]>([]);
  enrollments = signal<EnrollmentSummary[]>([]);
  tutors = signal<User[]>([]);
  risks = entries(RISK);
  statuses = entries(ENROLLMENT_STATUS);
  m = { program_id: null as number | null, risk: null as string | null, status: null as string | null };
  t = { enrollment_id: null as number | null, tutor_id: null as number | null };
  individual: number | null = null;

  constructor() {
    this.api.get<Program[]>('/programs').subscribe(p => this.programs.set(p));
    this.api.get<EnrollmentSummary[]>('/enrollments').subscribe(e => this.enrollments.set(e));
    if (this.auth.role() !== 'tutor') this.api.get<Page<User>>('/users', { role: 'tutor' }).subscribe(r => this.tutors.set(r.items));
  }

  dl(url: string, params: object, format: string) {
    this.api.download(url, { ...(params as Record<string, string | number | null>), format }, `reporte.${format}`);
  }
}
