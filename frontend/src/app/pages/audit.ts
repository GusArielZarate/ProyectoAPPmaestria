import { JsonPipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { ApiService } from '../core/api';
import { ROLE } from '../core/labels';
import { AuditEntry, Page } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-audit',
  imports: [UI, JsonPipe],
  template: `
  <h1>Bitácora de auditoría</h1>
  <div class="filters">
    <mat-form-field><mat-label>Buscar en descripción</mat-label><input matInput [(ngModel)]="f.q" (keyup.enter)="load(0)"></mat-form-field>
    <mat-form-field><mat-label>Acción</mat-label><mat-select [(ngModel)]="f.action" (selectionChange)="load(0)">
      <mat-option [value]="null">Todas</mat-option>@for (a of actions; track a) { <mat-option [value]="a">{{ a }}</mat-option> }</mat-select></mat-form-field>
    <mat-form-field><mat-label>Desde</mat-label><input matInput type="date" [(ngModel)]="f.date_from" (change)="load(0)"></mat-form-field>
    <mat-form-field><mat-label>Hasta</mat-label><input matInput type="date" [(ngModel)]="f.date_to" (change)="load(0)"></mat-form-field>
    <button mat-stroked-button (click)="load(0)"><mat-icon>search</mat-icon>Filtrar</button>
  </div>
  <mat-card><div class="table-wrap"><table class="data-table">
    <thead><tr><th>Fecha y hora</th><th>Usuario</th><th>Rol</th><th>Acción</th><th>Entidad</th><th>Descripción</th><th>IP</th></tr></thead>
    <tbody>@for (a of page().items; track a.id) {
      <tr><td class="nowrap">{{ a.timestamp | fecha }}</td><td>{{ a.actor_name }}</td><td>{{ a.actor_role | label:roles }}</td>
        <td><code>{{ a.action }}</code></td><td>{{ a.entity_type }} {{ a.entity_id ?? '' }}</td>
        <td>{{ a.description }}
          @if (a.enrollment_id) { · <a [routerLink]="['/inscripciones', a.enrollment_id]">ver inscripción</a> }
          @if (a.data) { <details><summary class="small">datos</summary><pre class="small">{{ a.data | json }}</pre></details> }</td>
        <td>{{ a.ip_address ?? '—' }}</td></tr>
    }</tbody>
  </table></div>
  <div class="pager"><span>{{ skip + 1 }}–{{ skip + page().items.length }} de {{ page().total }}</span>
    <button mat-button [disabled]="skip === 0" (click)="load(skip - 50)">Anterior</button>
    <button mat-button [disabled]="skip + 50 >= page().total" (click)="load(skip + 50)">Siguiente</button></div>
  </mat-card>`,
})
export class AuditPage {
  private api = inject(ApiService);
  page = signal<Page<AuditEntry>>({ items: [], total: 0 });
  skip = 0;
  roles = ROLE;
  f = { q: '', action: null as string | null, date_from: '', date_to: '' };
  actions = ['login', 'login_failed', 'user_registered', 'user_created', 'user_updated', 'profile_updated', 'program_created',
    'call_created', 'course_created', 'activity_created', 'activity_updated', 'enrollment_created', 'tutor_assigned',
    'enrollment_status_changed', 'evidence_uploaded', 'evidence_approved', 'evidence_rejected', 'evidence_downloaded',
    'followup_created', 'followup_updated', 'followup_answered', 'notification_sent', 'report_generated',
    'risk_settings_updated', 'alerts_run'];
  constructor() { this.load(0); }
  load(skip: number) {
    this.skip = skip;
    this.api.get<Page<AuditEntry>>('/audit', { ...this.f, skip, limit: 50 }).subscribe(p => this.page.set(p));
  }
}
