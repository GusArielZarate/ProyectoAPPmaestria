import { Component, inject, signal } from '@angular/core';
import { FormBuilder, Validators } from '@angular/forms';
import { MatSnackBar } from '@angular/material/snack-bar';
import { Router } from '@angular/router';
import { ApiService } from '../core/api';
import { AuthService } from '../core/auth';
import { ROLE } from '../core/labels';
import { Call, EnrollmentSummary, User } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-profile',
  imports: [UI],
  template: `
  <h1>Mi perfil</h1>
  <div class="grid-2">
    <mat-card class="pad"><h3>Información personal · {{ roleLabel }}</h3>
      <form [formGroup]="form" (ngSubmit)="save()" class="form-grid two">
        <mat-form-field class="span-2"><mat-label>Nombre completo</mat-label><input matInput formControlName="full_name"></mat-form-field>
        <mat-form-field><mat-label>Teléfono</mat-label><input matInput formControlName="phone"></mat-form-field>
        @if (isApplicant) {
          <mat-form-field><mat-label>Documento de identidad</mat-label><input matInput formControlName="document_id"></mat-form-field>
          <mat-form-field><mat-label>Fecha de nacimiento</mat-label><input matInput type="date" formControlName="birth_date"></mat-form-field>
          <mat-form-field><mat-label>Ciudad</mat-label><input matInput formControlName="city"></mat-form-field>
          <mat-form-field class="span-2"><mat-label>Dirección</mat-label><input matInput formControlName="address"></mat-form-field>
          <mat-form-field><mat-label>Título de grado</mat-label><input matInput formControlName="undergraduate_degree"></mat-form-field>
          <mat-form-field><mat-label>Universidad</mat-label><input matInput formControlName="university"></mat-form-field>
          <mat-form-field><mat-label>Año de graduación</mat-label><input matInput type="number" formControlName="graduation_year"></mat-form-field>
          <mat-form-field><mat-label>Trabajo actual</mat-label><input matInput formControlName="current_job"></mat-form-field>
        }
        <div class="actions span-2"><button mat-flat-button [disabled]="form.invalid">Guardar</button></div>
      </form>
    </mat-card>
    <div>
      @if (isApplicant) {
        <mat-card class="pad mb"><h3>Inscripción a un programa de maestría</h3>
          @if (enrollments().length) {
            <p>Programas en los que estás inscrito:</p>
            <ul>@for (e of enrollments(); track e.id) { <li><a [routerLink]="['/inscripciones', e.id]">{{ e.program_name }} · {{ e.call_name }}</a></li> }</ul>
          }
          <mat-form-field class="full"><mat-label>Convocatoria abierta</mat-label><mat-select [(ngModel)]="callId">
            @for (c of calls(); track c.id) { <mat-option [value]="c.id">{{ c.program_name }} · {{ c.name }} (hasta {{ c.end_date | fecha }})</mat-option> }
          </mat-select></mat-form-field>
          @if (selectedCall(); as c) { <p class="small">{{ c.requirements }}</p> }
          <button mat-flat-button [disabled]="!callId" (click)="enroll()"><mat-icon>how_to_reg</mat-icon>Inscribirme</button>
        </mat-card>
      }
      <mat-card class="pad"><h3>Cambiar contraseña</h3>
        <form [formGroup]="pw" (ngSubmit)="changePw()">
          <mat-form-field class="full"><mat-label>Contraseña actual</mat-label><input matInput type="password" formControlName="current_password"></mat-form-field>
          <mat-form-field class="full"><mat-label>Nueva contraseña</mat-label><input matInput type="password" formControlName="new_password"></mat-form-field>
          <button mat-stroked-button [disabled]="pw.invalid">Actualizar</button>
        </form></mat-card>
    </div>
  </div>`,
})
export class ProfilePage {
  private api = inject(ApiService);
  private auth = inject(AuthService);
  private snack = inject(MatSnackBar);
  private router = inject(Router);
  private fb = inject(FormBuilder);
  isApplicant = this.auth.role() === 'applicant';
  roleLabel = ROLE[this.auth.role() ?? ''];
  calls = signal<Call[]>([]);
  enrollments = signal<EnrollmentSummary[]>([]);
  callId: number | null = null;
  form = this.fb.group({
    full_name: ['', [Validators.required, Validators.minLength(3)]], phone: [''], document_id: [''], birth_date: [''],
    address: [''], city: [''], undergraduate_degree: [''], university: [''],
    graduation_year: [null as number | null, [Validators.min(1950), Validators.max(2100)]], current_job: [''],
  });
  pw = this.fb.nonNullable.group({ current_password: ['', Validators.required], new_password: ['', [Validators.required, Validators.minLength(8)]] });

  constructor() {
    this.api.get<User>('/auth/me').subscribe(u => this.form.patchValue({ full_name: u.full_name, phone: u.phone, ...(u.profile ?? {}) }));
    if (this.isApplicant) {
      this.api.get<Call[]>('/calls').subscribe(c => this.calls.set(c));
      this.api.get<EnrollmentSummary[]>('/enrollments').subscribe(e => this.enrollments.set(e));
    }
  }

  selectedCall() { return this.calls().find(c => c.id === this.callId); }

  save() {
    const body: Record<string, unknown> = {};
    Object.entries(this.form.getRawValue()).forEach(([k, v]) => { body[k] = v === '' ? null : v; });
    if (!this.isApplicant) { Object.keys(body).forEach(k => { if (!['full_name', 'phone'].includes(k)) delete body[k]; }); }
    this.api.put('/users/me/profile', body).subscribe(() => { this.snack.open('Perfil actualizado', 'OK', { duration: 3000 }); this.auth.refreshMe(); });
  }

  enroll() {
    this.api.post<EnrollmentSummary>('/enrollments', { call_id: this.callId }).subscribe(e => {
      this.snack.open('Inscripción registrada. Revisa tu correo.', 'OK', { duration: 4000 });
      this.router.navigate(['/inscripciones', e.id]);
    });
  }

  changePw() { this.api.post('/auth/change-password', this.pw.getRawValue()).subscribe(() => {
    this.snack.open('Contraseña actualizada', 'OK', { duration: 3000 }); this.pw.reset(); }); }
}
