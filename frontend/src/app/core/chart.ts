import { AfterViewInit, Component, ElementRef, OnDestroy, effect, input, signal, viewChild } from '@angular/core';
import { Chart, registerables } from 'chart.js';

Chart.register(...registerables);

/** Paleta: series categóricas en orden fijo y colores de estado reservados (con etiqueta siempre). */
export const SERIES = ['#257de0', '#f47230', '#00b894'];
export const STATUS = { good: '#0aac23', warning: '#fbb315', serious: '#f18a59', critical: '#dc3c3d', neutral: '#9e9e9e' };

export interface Series { label: string; data: number[]; colors?: string[]; color?: string; }

@Component({
  selector: 'app-chart',
  template: `
    <div class="chart-box" [style.height.px]="height()"><canvas #c role="img" [attr.aria-label]="title()"></canvas></div>
    <button type="button" class="link-btn" (click)="showTable.set(!showTable())">
      {{ showTable() ? 'Ocultar tabla' : 'Ver como tabla' }}</button>
    @if (showTable()) {
      <table class="data-table compact">
        <thead><tr><th></th>@for (s of series(); track s.label) { <th>{{ s.label }}</th> }</tr></thead>
        <tbody>@for (l of labels(); track $index; let i = $index) {
          <tr><td>{{ l }}</td>@for (s of series(); track s.label) { <td>{{ s.data[i] }}</td> }</tr>
        }</tbody>
      </table>
    }`,
})
export class ChartComponent implements AfterViewInit, OnDestroy {
  title = input('');
  labels = input.required<string[]>();
  series = input.required<Series[]>();
  horizontal = input(false);
  stacked = input(false);
  height = input(240);
  showTable = signal(false);
  private canvas = viewChild.required<ElementRef<HTMLCanvasElement>>('c');
  private chart?: Chart;
  private ready = signal(false);

  constructor() {
    effect(() => {
      const labels = this.labels(), series = this.series();
      if (!this.ready()) return;
      this.chart?.destroy();
      const multi = series.length > 1;
      this.chart = new Chart(this.canvas().nativeElement, {
        type: 'bar',
        data: {
          labels,
          datasets: series.map((s, i) => ({
            label: s.label, data: s.data,
            backgroundColor: s.colors ?? s.color ?? SERIES[i],
            borderRadius: 4, borderSkipped: 'start', borderColor: '#ffffff', borderWidth: this.stacked() ? 2 : 0,
            maxBarThickness: 28,
          })),
        },
        options: {
          indexAxis: this.horizontal() ? 'y' : 'x',
          responsive: true, maintainAspectRatio: false,
          interaction: { mode: 'nearest', intersect: false, axis: this.horizontal() ? 'y' : 'x' },
          plugins: {
            legend: { display: multi, position: 'top', align: 'start', labels: { boxWidth: 10, color: '#444' } },
            tooltip: { enabled: true },
          },
          scales: {
            x: { stacked: this.stacked(), grid: { display: this.horizontal(), color: '#eeeeee' }, ticks: { color: '#555', precision: 0 } },
            y: { stacked: this.stacked(), grid: { display: !this.horizontal(), color: '#eeeeee' }, ticks: { color: '#555', precision: 0 },
                 beginAtZero: true },
          },
        },
      });
    });
  }

  ngAfterViewInit(): void { this.ready.set(true); }
  ngOnDestroy(): void { this.chart?.destroy(); }
}
