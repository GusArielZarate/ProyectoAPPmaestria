import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, Pipe, PipeTransform, input } from '@angular/core';
import { FormsModule, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatChipsModule } from '@angular/material/chips';
import { MatDividerModule } from '@angular/material/divider';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import { RouterLink } from '@angular/router';
import { RISK } from './labels';

/** Fechas: la API guarda UTC sin zona; se muestran en la hora local del navegador. */
@Pipe({ name: 'fecha' })
export class FechaPipe implements PipeTransform {
  private dp = new DatePipe('es');
  transform(value: string | null | undefined, format = 'dd/MM/yyyy HH:mm'): string {
    if (!value) return '—';
    let d: Date;
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      const [y, m, day] = value.split('-').map(Number);
      d = new Date(y, m - 1, day);
      if (format === 'dd/MM/yyyy HH:mm') format = 'dd/MM/yyyy';
    } else {
      d = new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : value + 'Z');
    }
    return this.dp.transform(d, format) ?? '—';
  }
}

@Pipe({ name: 'label' })
export class LabelPipe implements PipeTransform {
  transform(value: string | null | undefined, map: Record<string, string>): string {
    return value ? (map[value] ?? value) : '—';
  }
}

/** Semáforo de riesgo. */
@Component({
  selector: 'app-risk',
  template: `<span class="risk risk-{{ level() }}" [matTooltip]="reasons().join(' · ')">
    <span class="dot"></span>{{ labels[level()] }}</span>`,
  imports: [MatTooltipModule],
})
export class RiskBadge {
  level = input.required<string>();
  reasons = input<string[]>([]);
  labels = RISK;
}

@Component({
  selector: 'app-status',
  template: `<span class="status status-{{ value() }}">{{ map()[value()] ?? value() }}</span>`,
})
export class StatusChip {
  value = input.required<string>();
  map = input.required<Record<string, string>>();
}

export const UI = [
  MatButtonModule, MatCardModule, MatCheckboxModule, MatChipsModule, MatDividerModule, MatExpansionModule,
  MatFormFieldModule, MatIconModule, MatInputModule, MatProgressBarModule, MatSelectModule, MatSlideToggleModule,
  MatTabsModule, MatTooltipModule, FormsModule, ReactiveFormsModule, RouterLink, FechaPipe, LabelPipe, RiskBadge,
  StatusChip, DecimalPipe,
];
