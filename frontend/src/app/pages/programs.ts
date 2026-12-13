import { Component, inject, signal } from '@angular/core';
import { FormBuilder, Validators } from '@angular/forms';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ApiService } from '../core/api';
import { AuthService } from '../core/auth';
import { CALL_STATUS, entries } from '../core/labels';
import { Call, Page, Program, User } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-programs',
  imports: [UI],
  template: `
  <div class="row-between wrap"><h1>Programas de maestría y convocatorias</h1>
    <button mat-flat-button (click)="editProgram(null)"><mat-icon>add</mat-icon>Nuevo programa</button></div>

  @if (showProgramForm()) {
    <mat-card class="pad form-card">
      <h3>{{ programForm.value.id ? 'Editar programa' : 'Nuevo programa' }}</h3>
      <form [formGroup]="programForm" (ngSubmit)="saveProgram()" class="form-grid">
        <mat-form-field><mat-label>Código</mat-label><input matInput formControlName="code"></mat-form-field>
        <mat-form-field class="span-2"><mat-label>Nombre</mat-label><input matInput formControlName="name"></mat-form-field>
        @if (auth.role() === 'admin') {
          <mat-form-field><mat-label>Coordinador</mat-label><mat-select formControlName="coordinator_id">
            <mat-option [value]="null">Sin asignar</mat-option>
            @for (c of coordinators(); track c.id) { <mat-option [value]="c.id">{{ c.full_name }}</mat-option> }
          </mat-select></mat-form-field>
        }
        <mat-form-field class="span-3"><mat-label>Descripción</mat-label><textarea matInput formControlName="description" rows="2"></textarea></mat-form-field>
        <mat-slide-toggle formControlName="is_active">Activo</mat-slide-toggle>
        <div class="actions span-3"><button mat-button type="button" (click)="showProgramForm.set(false)">Cancelar</button>
          <button mat-flat-button [disabled]="programForm.invalid">Guardar</button></div>
      </form>
    </mat-card>
  }

  <mat-accordion multi>
    @for (p of programs(); track p.id) {
      <mat-expansion-panel>
        <mat-expansion-panel-header>
          <mat-panel-title><strong>{{ p.code }}</strong>&nbsp;· {{ p.name }}</mat-panel-title>
          <mat-panel-description>{{ p.coordinator_name ?? 'Sin coordinador' }} · {{ p.is_active ? 'Activo' : 'Inactivo' }}</mat-panel-description>
        </mat-expansion-panel-header>
        <p>{{ p.description }}</p>
        <div class="actions-left">
          <button mat-stroked-button (click)="editProgram(p)"><mat-icon>edit</mat-icon>Editar programa</button>
          <button mat-stroked-button (click)="editCall(p.id, null)"><mat-icon>add</mat-icon>Nueva convocatoria</button>
        </div>
        @if (callFormFor() === p.id) {
          <mat-card class="pad form-card">
            <h3>{{ callForm.value.id ? 'Editar convocatoria' : 'Nueva convocatoria' }}</h3>
            <form [formGroup]="callForm" (ngSubmit)="saveCall(p.id)" class="form-grid">
              <mat-form-field class="span-2"><mat-label>Nombre</mat-label><input matInput formControlName="name"></mat-form-field>
              <mat-form-field><mat-label>Estado</mat-label><mat-select formControlName="status">
                @for (s of callStatuses; track s.value) { <mat-option [value]="s.value">{{ s.label }}</mat-option> }</mat-select></mat-form-field>
              <mat-form-field><mat-label>Fecha de inicio</mat-label><input matInput type="date" formControlName="start_date"></mat-form-field>
              <mat-form-field><mat-label>Fecha de cierre</mat-label><input matInput type="date" formControlName="end_date"></mat-form-field>
              <mat-form-field><mat-label>% mínimo de avance para aprobar</mat-label><input matInput type="number" min="0" max="100" formControlName="min_completion_pct"></mat-form-field>
              <mat-form-field class="span-3"><mat-label>Requisitos de aprobación</mat-label><textarea matInput rows="2" formControlName="requirements"></textarea></mat-form-field>
              <div class="actions span-3"><button mat-button type="button" (click)="callFormFor.set(null)">Cancelar</button>
                <button mat-flat-button [disabled]="callForm.invalid">Guardar</button></div>
            </form>
          </mat-card>
        }
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>Convocatoria</th><th>Inicio</th><th>Cierre</th><th>Estado</th><th>% mínimo</th><th>Inscritos</th><th></th></tr></thead>
          <tbody>
            @for (c of callsOf(p.id); track c.id) {
              <tr><td>{{ c.name }}</td><td>{{ c.start_date | fecha }}</td><td>{{ c.end_date | fecha }}</td>
                <td><app-status [value]="c.status" [map]="callStatusMap" /></td><td>{{ c.min_completion_pct }}%</td>
                <td><a [routerLink]="['/postulantes']" [queryParams]="{ call_id: c.id }">{{ c.enrolled_count }}</a></td>
                <td class="nowrap"><button mat-icon-button matTooltip="Editar" (click)="editCall(p.id, c)"><mat-icon>edit</mat-icon></button>
                  <a mat-icon-button matTooltip="Cursos" [routerLink]="['/cursos']" [queryParams]="{ call_id: c.id }"><mat-icon>menu_book</mat-icon></a></td></tr>
            } @empty { <tr><td colspan="7">Sin convocatorias.</td></tr> }
          </tbody>
        </table></div>
      </mat-expansion-panel>
    }
  </mat-accordion>`,
})
export class ProgramsPage {
  auth = inject(AuthService);
  private api = inject(ApiService);
  private snack = inject(MatSnackBar);
  private fb = inject(FormBuilder);
  programs = signal<Program[]>([]);
  calls = signal<Call[]>([]);
  coordinators = signal<User[]>([]);
  showProgramForm = signal(false);
  callFormFor = signal<number | null>(null);
  callStatuses = entries(CALL_STATUS);
  callStatusMap = CALL_STATUS;

  programForm = this.fb.group({
    id: [null as number | null], code: ['', [Validators.required, Validators.maxLength(30)]],
    name: ['', [Validators.required, Validators.minLength(3)]], description: [''],
    coordinator_id: [null as number | null], is_active: [true],
  });
  callForm = this.fb.group({
    id: [null as number | null], name: ['', [Validators.required, Validators.minLength(3)]],
    start_date: ['', Validators.required], end_date: ['', Validators.required],
    min_completion_pct: [100, [Validators.min(0), Validators.max(100)]], requirements: [''], status: ['draft'],
  });

  constructor() {
    this.load();
    if (this.auth.role() === 'admin') {
      this.api.get<Page<User>>('/users', { role: 'coordinator', limit: 200 }).subscribe(r => this.coordinators.set(r.items));
    }
  }

  load() {
    this.api.get<Program[]>('/programs').subscribe(p => this.programs.set(p));
    this.api.get<Call[]>('/calls').subscribe(c => this.calls.set(c));
  }

  callsOf(id: number) { return this.calls().filter(c => c.program_id === id); }

  editProgram(p: Program | null) {
    this.programForm.reset({ id: p?.id ?? null, code: p?.code ?? '', name: p?.name ?? '', description: p?.description ?? '',
      coordinator_id: p?.coordinator_id ?? null, is_active: p?.is_active ?? true });
    this.showProgramForm.set(true);
  }

  saveProgram() {
    const { id, ...body } = this.programForm.getRawValue();
    const req = id ? this.api.put(`/programs/${id}`, body) : this.api.post('/programs', body);
    req.subscribe(() => { this.snack.open('Programa guardado', 'OK', { duration: 3000 }); this.showProgramForm.set(false); this.load(); });
  }

  editCall(programId: number, c: Call | null) {
    this.callForm.reset({ id: c?.id ?? null, name: c?.name ?? '', start_date: c?.start_date ?? '', end_date: c?.end_date ?? '',
      min_completion_pct: c?.min_completion_pct ?? 100, requirements: c?.requirements ?? '', status: c?.status ?? 'draft' });
    this.callFormFor.set(programId);
  }

  saveCall(programId: number) {
    const { id, ...body } = this.callForm.getRawValue();
    const req = id ? this.api.put(`/calls/${id}`, body) : this.api.post(`/programs/${programId}/calls`, body);
    req.subscribe(() => { this.snack.open('Convocatoria guardada', 'OK', { duration: 3000 }); this.callFormFor.set(null); this.load(); });
  }
}
