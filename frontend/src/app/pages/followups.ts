import { Component, inject, signal } from '@angular/core';
import { ApiService } from '../core/api';
import { CASE_STATUS, CONTACT_RESULT, CONTACT_TYPE, entries } from '../core/labels';
import { FollowUp } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-followups',
  imports: [UI],
  template: `
  <div class="row-between wrap"><h1>Seguimientos</h1>
    <div class="filters">
      <mat-form-field><mat-label>Estado del caso</mat-label><mat-select [(ngModel)]="caseStatus" (selectionChange)="load()">
        <mat-option [value]="null">Todos</mat-option>
        @for (s of caseStatuses; track s.value) { <mat-option [value]="s.value">{{ s.label }}</mat-option> }</mat-select></mat-form-field>
      <mat-slide-toggle [(ngModel)]="unanswered" (change)="load()">Solo sin respuesta</mat-slide-toggle>
    </div></div>
  <mat-card><div class="table-wrap"><table class="data-table">
    <thead><tr><th>N.º</th><th>Fecha</th><th>Postulante</th><th>Responsable</th><th>Contacto</th><th>Resultado</th>
      <th>Respuesta</th><th>Próxima acción</th><th>Estado</th></tr></thead>
    <tbody>@for (f of rows(); track f.id) {
      <tr><td><a [routerLink]="['/inscripciones', f.enrollment_id]">{{ f.code }}</a></td><td>{{ f.contact_at | fecha }}</td>
        <td>{{ f.applicant_name }}</td><td>{{ f.tutor_name }}</td><td>{{ f.contact_type | label:L.contact }}</td>
        <td>{{ f.result | label:L.result }}</td><td>{{ f.applicant_response ?? '—' }}</td>
        <td>{{ f.next_action ?? '—' }} @if (f.next_action_date) { <div class="small muted">{{ f.next_action_date | fecha }}</div> }</td>
        <td><app-status [value]="f.case_status" [map]="L.case" /></td></tr>
    } @empty { <tr><td colspan="9">Sin seguimientos.</td></tr> }</tbody>
  </table></div></mat-card>`,
})
export class FollowupsPage {
  private api = inject(ApiService);
  rows = signal<FollowUp[]>([]);
  caseStatus: string | null = null;
  unanswered = false;
  caseStatuses = entries(CASE_STATUS);
  L = { contact: CONTACT_TYPE, result: CONTACT_RESULT, case: CASE_STATUS };
  constructor() { this.load(); }
  load() {
    this.api.get<FollowUp[]>('/followups', { case_status: this.caseStatus, unanswered: this.unanswered || null })
      .subscribe(r => this.rows.set(r));
  }
}
