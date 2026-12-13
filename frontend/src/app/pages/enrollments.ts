import { Component, inject, input, signal } from '@angular/core';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ApiService } from '../core/api';
import { AuthService } from '../core/auth';
import { ENROLLMENT_STATUS, RISK, entries } from '../core/labels';
import { EnrollmentSummary, Page, Program, User } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-enrollments',
  imports: [UI],
  template: `
  <div class="row-between wrap"><h1>{{ auth.role() === 'tutor' ? 'Mis postulantes' : 'Postulantes inscritos' }}</h1>
    <div class="actions-left">
      <button mat-stroked-button (click)="export('xlsx')"><mat-icon>table_view</mat-icon>Excel</button>
      <button mat-stroked-button (click)="export('pdf')"><mat-icon>picture_as_pdf</mat-icon>PDF</button>
    </div></div>
  <div class="filters">
    <mat-form-field><mat-label>Buscar</mat-label><input matInput [(ngModel)]="f.q" (keyup.enter)="load()"></mat-form-field>
    <mat-form-field><mat-label>Programa</mat-label><mat-select [(ngModel)]="f.program_id" (selectionChange)="load()">
      <mat-option [value]="null">Todos</mat-option>
      @for (p of programs(); track p.id) { <mat-option [value]="p.id">{{ p.name }}</mat-option> }</mat-select></mat-form-field>
    <mat-form-field><mat-label>Estado</mat-label><mat-select [(ngModel)]="f.status" (selectionChange)="load()">
      <mat-option [value]="null">Todos</mat-option>
      @for (s of statuses; track s.value) { <mat-option [value]="s.value">{{ s.label }}</mat-option> }</mat-select></mat-form-field>
    <mat-form-field><mat-label>Riesgo</mat-label><mat-select [(ngModel)]="f.risk" (selectionChange)="load()">
      <mat-option [value]="null">Todos</mat-option>
      @for (s of risks; track s.value) { <mat-option [value]="s.value">{{ s.label }}</mat-option> }</mat-select></mat-form-field>
    @if (auth.role() !== 'tutor') {
      <mat-form-field><mat-label>Tutor</mat-label><mat-select [(ngModel)]="f.tutor_id" (selectionChange)="load()">
        <mat-option [value]="null">Todos</mat-option>
        @for (t of tutors(); track t.id) { <mat-option [value]="t.id">{{ t.full_name }}</mat-option> }</mat-select></mat-form-field>
    }
  </div>
  <mat-card>
    <div class="table-wrap"><table class="data-table">
      <thead><tr><th>Postulante</th><th>Programa</th><th>Inscripción</th><th>Avance</th><th>Días al plazo</th><th>Pend./Venc.</th>
        <th>Tutor</th><th>Seguim.</th><th>Estado</th><th>Riesgo</th></tr></thead>
      <tbody>
        @for (e of rows(); track e.id) {
          <tr>
            <td><a [routerLink]="['/inscripciones', e.id]">{{ e.applicant_name }}</a><div class="small muted">{{ e.applicant_email }}</div></td>
            <td>{{ e.program_name }}<div class="small muted">{{ e.call_name }}</div></td>
            <td>{{ e.enrolled_at | fecha:'dd/MM/yyyy' }}</td>
            <td class="progress-cell"><mat-progress-bar mode="determinate" [value]="e.progress_pct" />{{ e.progress_pct | number:'1.0-1' }}%</td>
            <td>{{ e.days_remaining ?? '—' }}</td>
            <td>{{ e.pending }} / <span [class.text-critical]="e.overdue">{{ e.overdue }}</span></td>
            <td>
              @if (auth.role() === 'tutor') { {{ e.tutor_name }} } @else {
                <mat-select class="inline-select" [ngModel]="e.tutor_id" (ngModelChange)="assign(e, $event)" placeholder="Asignar">
                  <mat-option [value]="null">Sin tutor</mat-option>
                  @for (t of tutors(); track t.id) { <mat-option [value]="t.id">{{ t.full_name }}</mat-option> }
                </mat-select>
              }
            </td>
            <td>{{ e.followups }}</td>
            <td><app-status [value]="e.status" [map]="statusMap" /></td>
            <td><app-risk [level]="e.risk_level" [reasons]="e.risk_reasons" /></td>
          </tr>
        } @empty { <tr><td colspan="10">Sin resultados.</td></tr> }
      </tbody>
    </table></div>
  </mat-card>`,
})
export class EnrollmentsPage {
  auth = inject(AuthService);
  private api = inject(ApiService);
  private snack = inject(MatSnackBar);
  call_id = input<string>();
  rows = signal<EnrollmentSummary[]>([]);
  programs = signal<Program[]>([]);
  tutors = signal<User[]>([]);
  statuses = entries(ENROLLMENT_STATUS);
  risks = entries(RISK);
  statusMap = ENROLLMENT_STATUS;
  f: { q: string; program_id: number | null; status: string | null; risk: string | null; tutor_id: number | null; call_id: number | null } =
    { q: '', program_id: null, status: null, risk: null, tutor_id: null, call_id: null };

  ngOnInit() {
    this.f.call_id = this.call_id() ? Number(this.call_id()) : null;
    this.api.get<Program[]>('/programs').subscribe(p => this.programs.set(p));
    if (this.auth.role() !== 'tutor') {
      this.api.get<Page<User>>('/users', { role: 'tutor', limit: 200 }).subscribe(r => this.tutors.set(r.items));
    }
    this.load();
  }

  load() { this.api.get<EnrollmentSummary[]>('/enrollments', this.f).subscribe(r => this.rows.set(r)); }

  assign(e: EnrollmentSummary, tutorId: number | null) {
    this.api.patch(`/enrollments/${e.id}`, { tutor_id: tutorId }).subscribe(() => {
      this.snack.open('Tutor asignado', 'OK', { duration: 3000 }); this.load();
    });
  }

  export(format: string) {
    const { q, ...filters } = this.f;
    this.api.download('/reports/matrix', { ...filters, format }, `matriz.${format}`);
  }
}
