import { Component, inject, signal } from '@angular/core';
import { FormBuilder, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../core/auth';
import { UI } from '../core/shared';

@Component({
  selector: 'app-login',
  imports: [UI],
  template: `
  <div class="auth-page">
    <mat-card class="auth-card">
      <div class="auth-brand"><img src="img/logo.png" alt="Logo" class="auth-logo">
        <h1>Cursos Preparatorios de Maestrías</h1><p>Gestión y seguimiento de postulantes</p></div>
      <form [formGroup]="form" (ngSubmit)="submit()">
        <mat-form-field class="full"><mat-label>Correo electrónico</mat-label>
          <input matInput formControlName="email" type="email" autocomplete="username" required></mat-form-field>
        <mat-form-field class="full"><mat-label>Contraseña</mat-label>
          <input matInput formControlName="password" type="password" autocomplete="current-password" required></mat-form-field>
        <button mat-flat-button class="full btn-gold" [disabled]="form.invalid || loading()">Ingresar <mat-icon iconPositionEnd>arrow_forward</mat-icon></button>
      </form>
      <p class="center">¿Eres postulante y no tienes cuenta? <a routerLink="/registro">Crear cuenta</a></p>
      <details class="demo"><summary>Usuarios de demostración (contraseña Maestria2026)</summary>
        @for (u of demo; track u[0]) { <button mat-button type="button" (click)="fill(u[0])">{{ u[1] }}: {{ u[0] }}</button> }
      </details>
    </mat-card>
  </div>`,
})
export class LoginPage {
  private auth = inject(AuthService);
  private router = inject(Router);
  loading = signal(false);
  form = inject(FormBuilder).nonNullable.group({
    email: ['', [Validators.required, Validators.email]], password: ['', Validators.required],
  });
  demo = [['admin@maestria.edu', 'Administrador'], ['coordinador@maestria.edu', 'Coordinador'],
          ['tutor@maestria.edu', 'Tutor'], ['camila.vega@correo.com', 'Postulante']];

  fill(email: string) { this.form.setValue({ email, password: 'Maestria2026' }); }

  submit() {
    this.loading.set(true);
    const { email, password } = this.form.getRawValue();
    this.auth.login(email, password).subscribe({
      next: () => this.router.navigateByUrl('/inicio'),
      error: () => this.loading.set(false),
    });
  }
}
