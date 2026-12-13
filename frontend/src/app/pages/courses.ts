import { Component, inject, input, signal } from '@angular/core';
import { FormBuilder, Validators } from '@angular/forms';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ApiService } from '../core/api';
import { ACTIVITY_TYPE, entries } from '../core/labels';
import { Activity, Call, Course } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-courses',
  imports: [UI],
  template: `
  <div class="row-between wrap"><h1>Cursos preparatorios y actividades</h1>
    <div class="filters">
      <mat-form-field><mat-label>Convocatoria</mat-label>
        <mat-select [ngModel]="callFilter()" (ngModelChange)="callFilter.set($event); load()">
          <mat-option [value]="null">Todas</mat-option>
          @for (c of calls(); track c.id) { <mat-option [value]="c.id">{{ c.program_name }} · {{ c.name }}</mat-option> }
        </mat-select></mat-form-field>
      <button mat-flat-button (click)="editCourse(null)"><mat-icon>add</mat-icon>Nuevo curso</button>
    </div>
  </div>

  @if (showCourseForm()) {
    <mat-card class="pad form-card"><h3>{{ courseForm.value.id ? 'Editar curso' : 'Nuevo curso' }}</h3>
      <form [formGroup]="courseForm" (ngSubmit)="saveCourse()" class="form-grid">
        <mat-form-field class="span-2"><mat-label>Nombre</mat-label><input matInput formControlName="name"></mat-form-field>
        <mat-form-field><mat-label>Programa / convocatoria</mat-label><mat-select formControlName="call_id">
          @for (c of calls(); track c.id) { <mat-option [value]="c.id">{{ c.program_name }} · {{ c.name }}</mat-option> }</mat-select></mat-form-field>
        <mat-form-field><mat-label>Inicio</mat-label><input matInput type="date" formControlName="start_date"></mat-form-field>
        <mat-form-field><mat-label>Fin</mat-label><input matInput type="date" formControlName="end_date"></mat-form-field>
        <mat-form-field><mat-label>Nota mínima de aprobación (0-100)</mat-label><input matInput type="number" formControlName="passing_score"></mat-form-field>
        <mat-form-field class="span-3"><mat-label>Descripción</mat-label><textarea matInput rows="2" formControlName="description"></textarea></mat-form-field>
        <mat-form-field class="span-3"><mat-label>Requisitos de aprobación</mat-label><textarea matInput rows="2" formControlName="requirements"></textarea></mat-form-field>
        <mat-slide-toggle formControlName="is_active">Activo</mat-slide-toggle>
        <div class="actions span-3"><button mat-button type="button" (click)="showCourseForm.set(false)">Cancelar</button>
          <button mat-flat-button [disabled]="courseForm.invalid">Guardar</button></div>
      </form></mat-card>
  }

  <mat-accordion multi>
    @for (c of courses(); track c.id) {
      <mat-expansion-panel>
        <mat-expansion-panel-header>
          <mat-panel-title>{{ c.name }}</mat-panel-title>
          <mat-panel-description>{{ c.program_name }} · {{ c.call_name }} · Ponderación {{ c.total_weight }}%
            @if (c.total_weight !== 100) { <mat-icon class="text-warning" matTooltip="Las ponderaciones no suman 100%">warning</mat-icon> }
          </mat-panel-description>
        </mat-expansion-panel-header>
        <p class="muted">{{ c.start_date | fecha }} – {{ c.end_date | fecha }} · Nota mínima {{ c.passing_score }} · {{ c.requirements }}</p>
        <div class="actions-left">
          <button mat-stroked-button (click)="editCourse(c)"><mat-icon>edit</mat-icon>Editar curso</button>
          <button mat-stroked-button (click)="editActivity(c.id, null)"><mat-icon>add</mat-icon>Nueva actividad / proyecto</button>
        </div>
        @if (activityFormFor() === c.id) {
          <mat-card class="pad form-card"><h3>{{ activityForm.value.id ? 'Editar actividad' : 'Nueva actividad' }}</h3>
            <form [formGroup]="activityForm" (ngSubmit)="saveActivity(c.id)" class="form-grid">
              <mat-form-field class="span-2"><mat-label>Título</mat-label><input matInput formControlName="title"></mat-form-field>
              <mat-form-field><mat-label>Tipo</mat-label><mat-select formControlName="type">
                @for (t of types; track t.value) { <mat-option [value]="t.value">{{ t.label }}</mat-option> }</mat-select></mat-form-field>
              <mat-form-field><mat-label>Ponderación (%)</mat-label><input matInput type="number" formControlName="weight"></mat-form-field>
              <mat-form-field><mat-label>Fecha límite</mat-label><input matInput type="datetime-local" formControlName="due_date"></mat-form-field>
              <mat-checkbox formControlName="is_mandatory">Obligatoria para aprobar</mat-checkbox>
              <mat-form-field class="span-3"><mat-label>Descripción / instrucciones</mat-label><textarea matInput rows="2" formControlName="description"></textarea></mat-form-field>
              <div class="actions span-3"><button mat-button type="button" (click)="activityFormFor.set(null)">Cancelar</button>
                <button mat-flat-button [disabled]="activityForm.invalid">Guardar</button></div>
            </form></mat-card>
        }
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>Actividad</th><th>Tipo</th><th>Ponderación</th><th>Fecha límite</th><th>Obligatoria</th><th></th></tr></thead>
          <tbody>@for (a of c.activities; track a.id) {
            <tr><td>{{ a.title }}</td><td>{{ a.type | label:typeMap }}</td><td>{{ a.weight }}%</td><td>{{ a.due_date | fecha }}</td>
              <td>{{ a.is_mandatory ? 'Sí' : 'No' }}</td>
              <td class="nowrap"><button mat-icon-button matTooltip="Editar" (click)="editActivity(c.id, a)"><mat-icon>edit</mat-icon></button>
                <button mat-icon-button matTooltip="Eliminar" (click)="deleteActivity(a)"><mat-icon>delete</mat-icon></button></td></tr>
          } @empty { <tr><td colspan="6">Sin actividades.</td></tr> }</tbody>
        </table></div>
      </mat-expansion-panel>
    } @empty { <p>No hay cursos.</p> }
  </mat-accordion>`,
})
export class CoursesPage {
  private api = inject(ApiService);
  private snack = inject(MatSnackBar);
  private fb = inject(FormBuilder);
  call_id = input<string>();
  calls = signal<Call[]>([]);
  courses = signal<Course[]>([]);
  callFilter = signal<number | null>(null);
  showCourseForm = signal(false);
  activityFormFor = signal<number | null>(null);
  types = entries(ACTIVITY_TYPE);
  typeMap = ACTIVITY_TYPE;

  courseForm = this.fb.group({
    id: [null as number | null], call_id: [null as number | null, Validators.required],
    name: ['', [Validators.required, Validators.minLength(3)]], description: [''],
    start_date: ['', Validators.required], end_date: ['', Validators.required],
    passing_score: [70, [Validators.min(0), Validators.max(100)]], requirements: [''], is_active: [true],
  });
  activityForm = this.fb.group({
    id: [null as number | null], title: ['', [Validators.required, Validators.minLength(3)]], description: [''],
    type: ['activity'], weight: [0, [Validators.required, Validators.min(0), Validators.max(100)]],
    due_date: ['', Validators.required], is_mandatory: [true],
  });

  ngOnInit() {
    if (this.call_id()) this.callFilter.set(Number(this.call_id()));
    this.api.get<Call[]>('/calls').subscribe(c => this.calls.set(c));
    this.load();
  }

  load() { this.api.get<Course[]>('/courses', { call_id: this.callFilter() }).subscribe(c => this.courses.set(c)); }

  editCourse(c: Course | null) {
    this.courseForm.reset({ id: c?.id ?? null, call_id: c?.call_id ?? this.callFilter(), name: c?.name ?? '',
      description: c?.description ?? '', start_date: c?.start_date ?? '', end_date: c?.end_date ?? '',
      passing_score: c?.passing_score ?? 70, requirements: c?.requirements ?? '', is_active: c?.is_active ?? true });
    this.showCourseForm.set(true);
  }

  saveCourse() {
    const { id, ...body } = this.courseForm.getRawValue();
    (id ? this.api.put(`/courses/${id}`, body) : this.api.post('/courses', body)).subscribe(() => {
      this.snack.open('Curso guardado', 'OK', { duration: 3000 }); this.showCourseForm.set(false); this.load();
    });
  }

  editActivity(courseId: number, a: Activity | null) {
    this.activityForm.reset({ id: a?.id ?? null, title: a?.title ?? '', description: a?.description ?? '',
      type: a?.type ?? 'activity', weight: a?.weight ?? 0, due_date: a ? toLocalInput(a.due_date) : '',
      is_mandatory: a?.is_mandatory ?? true });
    this.activityFormFor.set(courseId);
  }

  saveActivity(courseId: number) {
    const { id, due_date, ...rest } = this.activityForm.getRawValue();
    const body = { ...rest, due_date: new Date(due_date!).toISOString().slice(0, 19) };
    (id ? this.api.put(`/activities/${id}`, body) : this.api.post(`/courses/${courseId}/activities`, body)).subscribe(() => {
      this.snack.open('Actividad guardada', 'OK', { duration: 3000 }); this.activityFormFor.set(null); this.load();
    });
  }

  deleteActivity(a: Activity) {
    if (!confirm(`¿Eliminar la actividad "${a.title}"?`)) return;
    this.api.delete(`/activities/${a.id}`).subscribe(() => this.load());
  }
}

/** Convierte la fecha UTC de la API al formato de <input type="datetime-local"> en hora local. */
export function toLocalInput(utc: string): string {
  const d = new Date(utc.endsWith('Z') ? utc : utc + 'Z');
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
