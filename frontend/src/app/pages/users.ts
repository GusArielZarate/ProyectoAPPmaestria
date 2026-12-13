import { Component, inject, signal } from '@angular/core';
import { FormBuilder, Validators } from '@angular/forms';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ApiService } from '../core/api';
import { ROLE, entries } from '../core/labels';
import { Page, User } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-users',
  imports: [UI],
  template: `
  <div class="row-between wrap"><h1>Usuarios y roles</h1>
    <button mat-flat-button (click)="show.set(!show())"><mat-icon>person_add</mat-icon>Nuevo usuario</button></div>
  @if (show()) {
    <mat-card class="pad form-card"><form [formGroup]="form" (ngSubmit)="create()" class="form-grid">
      <mat-form-field><mat-label>Nombre completo</mat-label><input matInput formControlName="full_name"></mat-form-field>
      <mat-form-field><mat-label>Correo</mat-label><input matInput type="email" formControlName="email"></mat-form-field>
      <mat-form-field><mat-label>Rol</mat-label><mat-select formControlName="role">
        @for (r of roles; track r.value) { <mat-option [value]="r.value">{{ r.label }}</mat-option> }</mat-select></mat-form-field>
      <mat-form-field><mat-label>Teléfono</mat-label><input matInput formControlName="phone"></mat-form-field>
      <mat-form-field><mat-label>Contraseña inicial</mat-label><input matInput type="password" formControlName="password">
        <mat-hint>Mínimo 8 caracteres con letras y números</mat-hint></mat-form-field>
      <div class="actions"><button mat-flat-button [disabled]="form.invalid">Crear</button></div>
    </form></mat-card>
  }
  <div class="filters">
    <mat-form-field><mat-label>Buscar</mat-label><input matInput [(ngModel)]="q" (keyup.enter)="load()"></mat-form-field>
    <mat-form-field><mat-label>Rol</mat-label><mat-select [(ngModel)]="role" (selectionChange)="load()">
      <mat-option [value]="null">Todos</mat-option>@for (r of roles; track r.value) { <mat-option [value]="r.value">{{ r.label }}</mat-option> }</mat-select></mat-form-field>
  </div>
  <mat-card><div class="table-wrap"><table class="data-table">
    <thead><tr><th>Nombre</th><th>Correo</th><th>Rol</th><th>Último acceso</th><th>Activo</th></tr></thead>
    <tbody>@for (u of users(); track u.id) {
      <tr><td>{{ u.full_name }}</td><td>{{ u.email }}</td>
        <td><mat-select class="inline-select" [ngModel]="u.role" (ngModelChange)="update(u, { role: $event })">
          @for (r of roles; track r.value) { <mat-option [value]="r.value">{{ r.label }}</mat-option> }</mat-select></td>
        <td>{{ u.last_login_at | fecha }}</td>
        <td><mat-slide-toggle [ngModel]="u.is_active" (ngModelChange)="update(u, { is_active: $event })" /></td></tr>
    }</tbody>
  </table></div></mat-card>`,
})
export class UsersPage {
  private api = inject(ApiService);
  private snack = inject(MatSnackBar);
  users = signal<User[]>([]);
  show = signal(false);
  roles = entries(ROLE).filter(r => r.value !== 'system');
  q = '';
  role: string | null = null;
  form = inject(FormBuilder).nonNullable.group({
    full_name: ['', [Validators.required, Validators.minLength(3)]], email: ['', [Validators.required, Validators.email]],
    role: ['tutor', Validators.required], phone: [''],
    password: ['', [Validators.required, Validators.minLength(8), Validators.pattern(/^(?=.*\d)(?=.*[A-Za-z]).+$/)]],
  });
  constructor() { this.load(); }
  load() { this.api.get<Page<User>>('/users', { q: this.q, role: this.role, limit: 500 }).subscribe(r => this.users.set(r.items)); }
  create() {
    this.api.post('/users', this.form.getRawValue()).subscribe(() => {
      this.snack.open('Usuario creado', 'OK', { duration: 3000 }); this.form.reset(); this.show.set(false); this.load();
    });
  }
  update(u: User, body: Partial<User>) {
    this.api.patch(`/users/${u.id}`, body).subscribe({ next: () => this.load(), error: () => this.load() });
  }
}
