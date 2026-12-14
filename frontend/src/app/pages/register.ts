import { Component, inject, signal } from '@angular/core';
import { FormBuilder, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../core/auth';
import { UI } from '../core/shared';

@Component({
  selector: 'app-register',
  imports: [UI],
  template: `
  <div class="auth-page">
    <mat-card class="auth-card">
      <div class="auth-brand"><img src="img/logo.png" alt="Logo" class="auth-logo"><h1>Registro de postulante</h1></div>
      <form [formGroup]="form" (ngSubmit)="submit()">
        <mat-form-field class="full"><mat-label>Nombre completo</mat-label><input matInput formControlName="full_name" required>
          @if (form.controls.full_name.touched && form.controls.full_name.invalid) { <mat-error>Mínimo 3 caracteres</mat-error> }</mat-form-field>
        <mat-form-field class="full"><mat-label>Correo electrónico</mat-label><input matInput type="email" formControlName="email" required>
          @if (form.controls.email.touched && form.controls.email.invalid) { <mat-error>Correo inválido</mat-error> }</mat-form-field>
        <mat-form-field class="full"><mat-label>Teléfono</mat-label><input matInput formControlName="phone"></mat-form-field>
        <mat-form-field class="full"><mat-label>Contraseña</mat-label><input matInput type="password" formControlName="password" required>
          <mat-hint>Mínimo 8 caracteres, con letras y números</mat-hint>
          @if (form.controls.password.touched && form.controls.password.invalid) { <mat-error>Mínimo 8 caracteres con letras y números</mat-error> }</mat-form-field>
        <button mat-flat-button class="full btn-gold" [disabled]="form.invalid || loading()">Crear cuenta</button>
      </form>
      <p class="center"><a routerLink="/login">Ya tengo cuenta</a></p>
    </mat-card>
  </div>`,
})
export class RegisterPage {
  private auth = inject(AuthService);
  private router = inject(Router);
  loading = signal(false);
  form = inject(FormBuilder).nonNullable.group({
    full_name: ['', [Validators.required, Validators.minLength(3)]],
    email: ['', [Validators.required, Validators.email]],
    phone: [''],
    password: ['', [Validators.required, Validators.minLength(8), Validators.pattern(/^(?=.*\d)(?=.*[A-Za-z]).+$/)]],
  });

  submit() {
    this.loading.set(true);
    this.auth.register(this.form.getRawValue()).subscribe({
      next: () => this.router.navigateByUrl('/perfil'),
      error: () => this.loading.set(false),
    });
  }
}
