import { Component, inject, signal } from '@angular/core';
import { ApiService } from '../core/api';
import { EVIDENCE_STATUS, entries } from '../core/labels';
import { Evidence } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-evidences',
  imports: [UI],
  template: `
  <div class="row-between wrap"><h1>Evidencias</h1>
    <mat-form-field><mat-label>Estado</mat-label><mat-select [(ngModel)]="status" (selectionChange)="load()">
      <mat-option [value]="null">Todas</mat-option>
      @for (s of statuses; track s.value) { <mat-option [value]="s.value">{{ s.label }}</mat-option> }</mat-select></mat-form-field></div>
  <mat-card><div class="table-wrap"><table class="data-table">
    <thead><tr><th>Cargada</th><th>Postulante</th><th>Actividad</th><th>Archivo</th><th>Estado</th><th>Revisor</th><th></th></tr></thead>
    <tbody>@for (e of rows(); track e.id) {
      <tr><td>{{ e.uploaded_at | fecha }}</td><td>{{ e.applicant_name }}</td><td>{{ e.activity_title }}<div class="small muted">{{ e.course_name }}</div></td>
        <td><a href="javascript:void(0)" (click)="api.download('/evidences/' + e.id + '/download', {}, e.original_filename)">{{ e.original_filename }}</a></td>
        <td><app-status [value]="e.status" [map]="map" /></td><td>{{ e.reviewer_name ?? '—' }}</td>
        <td><a mat-stroked-button [routerLink]="['/inscripciones', e.enrollment_id]">{{ e.status === 'pending' ? 'Revisar' : 'Ver' }}</a></td></tr>
    } @empty { <tr><td colspan="7">No hay evidencias.</td></tr> }</tbody>
  </table></div></mat-card>`,
})
export class EvidencesPage {
  api = inject(ApiService);
  rows = signal<Evidence[]>([]);
  status: string | null = 'pending';
  statuses = entries(EVIDENCE_STATUS);
  map = EVIDENCE_STATUS;
  constructor() { this.load(); }
  load() { this.api.get<Evidence[]>('/evidences', { status: this.status }).subscribe(r => this.rows.set(r)); }
}
