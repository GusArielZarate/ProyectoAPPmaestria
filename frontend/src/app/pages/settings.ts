import { Component, inject, signal } from '@angular/core';
import { FormBuilder, Validators } from '@angular/forms';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ApiService } from '../core/api';
import { RiskSettings } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-settings',
  imports: [UI],
  template: `
  <h1>Criterios de riesgo y alertas</h1>
  <div class="grid-2">
    <mat-card class="pad"><h3>Semáforo de riesgo</h3>
      <form [formGroup]="form" (ngSubmit)="save()">
        <h4 class="text-critical">Riesgo alto si se cumple cualquiera:</h4>
        <mat-form-field class="full"><mat-label>Actividades vencidas sin entregar ≥</mat-label><input matInput type="number" formControlName="overdue_activities_high"></mat-form-field>
        <mat-form-field class="full"><mat-label>Días sin actividad ≥</mat-label><input matInput type="number" formControlName="inactivity_days_high"></mat-form-field>
        <mat-form-field class="full"><mat-label>Seguimientos consecutivos sin respuesta ≥</mat-label><input matInput type="number" formControlName="unanswered_followups_high"></mat-form-field>
        <h4 class="text-warning">Riesgo medio si se cumple cualquiera:</h4>
        <mat-form-field class="full"><mat-label>Actividad pendiente que vence en ≤ días</mat-label><input matInput type="number" formControlName="deadline_near_days_medium"></mat-form-field>
        <mat-form-field class="full"><mat-label>Brecha entre avance esperado y real ≥ (puntos %)</mat-label><input matInput type="number" formControlName="progress_gap_medium"></mat-form-field>
        <mat-form-field class="full"><mat-label>Avance menor a (%) con la mitad del período transcurrido</mat-label><input matInput type="number" formControlName="low_progress_pct_medium"></mat-form-field>
        <mat-form-field class="full"><mat-label>Evidencias rechazadas por corregir ≥</mat-label><input matInput type="number" formControlName="rejected_evidences_medium"></mat-form-field>
        <p class="small muted">Riesgo bajo: ninguna de las condiciones anteriores (avance adecuado y entregas dentro de plazo).</p>
        <button mat-flat-button [disabled]="form.invalid">Guardar criterios</button>
      </form>
    </mat-card>
    <mat-card class="pad"><h3>Alertas de vencimiento</h3>
      <p>El sistema envía correos automáticos al postulante (y a su tutor) <strong>15, 10, 5, 3 y 1 día</strong> antes de cada fecha límite
        de actividades sin entregar. El proceso corre a diario de forma automática; cada alerta se envía una sola vez por actividad,
        destinatario y umbral.</p>
      <p>Puede ejecutarlo ahora o simular otra fecha (útil para la demostración):</p>
      <div class="filters">
        <mat-form-field><mat-label>Fecha simulada (opcional)</mat-label><input matInput type="datetime-local" [(ngModel)]="asOf"></mat-form-field>
        <button mat-flat-button (click)="run()"><mat-icon>notifications_active</mat-icon>Ejecutar alertas</button>
      </div>
      @if (result(); as r) {
        <dl class="kv"><dt>Inscripciones revisadas</dt><dd>{{ r['enrollments_checked'] }}</dd>
          <dt>Correos a postulantes</dt><dd>{{ r['sent_to_applicants'] }}</dd><dt>Correos a tutores</dt><dd>{{ r['sent_to_tutors'] }}</dd>
          <dt>Duplicados evitados</dt><dd>{{ r['duplicates_skipped'] }}</dd></dl>
      }
      <a mat-stroked-button routerLink="/notificaciones">Ver notificaciones enviadas</a>
    </mat-card>
  </div>`,
})
export class SettingsPage {
  private api = inject(ApiService);
  private snack = inject(MatSnackBar);
  result = signal<Record<string, number> | null>(null);
  asOf = '';
  private n = [Validators.required, Validators.min(0)];
  form = inject(FormBuilder).nonNullable.group({
    inactivity_days_high: [14, this.n], unanswered_followups_high: [2, this.n], overdue_activities_high: [1, this.n],
    deadline_near_days_medium: [5, this.n], progress_gap_medium: [20, this.n], low_progress_pct_medium: [40, this.n],
    rejected_evidences_medium: [1, this.n],
  });
  constructor() { this.api.get<RiskSettings>('/risk-settings').subscribe(r => this.form.patchValue(r)); }
  save() { this.api.put('/risk-settings', this.form.getRawValue()).subscribe(() => this.snack.open('Criterios actualizados', 'OK', { duration: 3000 })); }
  run() {
    const as_of = this.asOf ? new Date(this.asOf).toISOString().slice(0, 19) : null;
    this.api.post<Record<string, number>>('/alerts/run', {}, { as_of }).subscribe(r => this.result.set(r));
  }
}
