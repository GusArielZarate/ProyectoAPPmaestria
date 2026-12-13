import { Component, inject, signal } from '@angular/core';
import { ApiService } from '../core/api';
import { AuthService } from '../core/auth';
import { Notification, Page } from '../core/models';
import { UI } from '../core/shared';

@Component({
  selector: 'app-notifications',
  imports: [UI],
  template: `
  <div class="row-between wrap"><h1>Notificaciones y correos</h1>
    @if (auth.role() === 'admin') { <mat-slide-toggle [(ngModel)]="all" (change)="load()">Ver todas las enviadas por el sistema</mat-slide-toggle> }</div>
  <p class="muted">{{ page().total }} notificaciones</p>
  <mat-accordion>
    @for (n of page().items; track n.id) {
      <mat-expansion-panel (opened)="read(n)">
        <mat-expansion-panel-header>
          <mat-panel-title [class.bold]="!n.is_read">{{ n.subject }}</mat-panel-title>
          <mat-panel-description>{{ n.created_at | fecha }} @if (all) { · {{ n.recipient_email }} } · {{ n.kind }}
            @if (n.status !== 'sent') { · <span class="text-critical">{{ n.status }}</span> }</mat-panel-description>
        </mat-expansion-panel-header>
        <pre class="mail">{{ n.body }}</pre>
      </mat-expansion-panel>
    }
  </mat-accordion>`,
})
export class NotificationsPage {
  private api = inject(ApiService);
  auth = inject(AuthService);
  page = signal<Page<Notification>>({ items: [], total: 0 });
  all = false;
  constructor() { this.load(); }
  load() { this.api.get<Page<Notification>>('/notifications', { mine: !this.all, limit: 200 }).subscribe(p => this.page.set(p)); }
  read(n: Notification) { if (!n.is_read && !this.all) this.api.post(`/notifications/${n.id}/read`).subscribe(); }
}
