import { BreakpointObserver } from '@angular/cdk/layout';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatToolbarModule } from '@angular/material/toolbar';
import { MatListModule } from '@angular/material/list';
import { MatMenuModule } from '@angular/material/menu';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { map } from 'rxjs';
import { AuthService } from '../core/auth';
import { ROLE } from '../core/labels';
import { Role } from '../core/models';
import { UI } from '../core/shared';

interface MenuItem { path: string; label: string; icon: string; roles: Role[]; }

const MENU: MenuItem[] = [
  { path: '/inicio', label: 'Inicio', icon: 'dashboard', roles: ['admin', 'coordinator', 'tutor', 'applicant'] },
  { path: '/programas', label: 'Programas y convocatorias', icon: 'school', roles: ['admin', 'coordinator'] },
  { path: '/cursos', label: 'Cursos y actividades', icon: 'menu_book', roles: ['admin', 'coordinator'] },
  { path: '/postulantes', label: 'Postulantes', icon: 'groups', roles: ['admin', 'coordinator', 'tutor'] },
  { path: '/evidencias', label: 'Evidencias', icon: 'fact_check', roles: ['admin', 'coordinator', 'tutor'] },
  { path: '/seguimientos', label: 'Seguimientos', icon: 'support_agent', roles: ['admin', 'coordinator', 'tutor'] },
  { path: '/reportes', label: 'Reportes', icon: 'summarize', roles: ['admin', 'coordinator', 'tutor'] },
  { path: '/auditoria', label: 'Bitácora de auditoría', icon: 'history', roles: ['admin', 'coordinator'] },
  { path: '/usuarios', label: 'Usuarios', icon: 'manage_accounts', roles: ['admin'] },
  { path: '/configuracion', label: 'Riesgo y alertas', icon: 'tune', roles: ['admin', 'coordinator'] },
  { path: '/perfil', label: 'Mi perfil', icon: 'person', roles: ['admin', 'coordinator', 'tutor', 'applicant'] },
  { path: '/notificaciones', label: 'Notificaciones', icon: 'notifications', roles: ['admin', 'coordinator', 'tutor', 'applicant'] },
];

@Component({
  selector: 'app-shell',
  imports: [MatSidenavModule, MatToolbarModule, MatListModule, MatMenuModule, RouterOutlet, RouterLink, RouterLinkActive, UI],
  template: `
  <mat-sidenav-container class="shell">
    <mat-sidenav #nav [mode]="mobile() ? 'over' : 'side'" [opened]="!mobile()" class="sidenav">
      <div class="brand"><img src="img/logo.png" alt="Logo" class="brand-logo"><span>Maestrías<br><small>Cursos preparatorios</small></span></div>
      <mat-nav-list>
        @for (m of menu(); track m.path) {
          <a mat-list-item [routerLink]="m.path" routerLinkActive="active" (click)="mobile() && nav.close()">
            <mat-icon matListItemIcon>{{ m.icon }}</mat-icon><span matListItemTitle>{{ m.label }}</span>
          </a>
        }
      </mat-nav-list>
    </mat-sidenav>
    <mat-sidenav-content>
      <mat-toolbar color="primary" class="topbar">
        @if (mobile()) { <button mat-icon-button (click)="nav.toggle()" aria-label="Menú"><mat-icon>menu</mat-icon></button> }
        <span class="title">Plataforma de Cursos Preparatorios</span>
        <span class="spacer"></span>
        <button mat-button [matMenuTriggerFor]="userMenu">
          <mat-icon>account_circle</mat-icon>
          @if (!mobile()) { {{ auth.user()?.full_name }} · {{ roleLabel() }} }
        </button>
        <mat-menu #userMenu="matMenu">
          <a mat-menu-item routerLink="/perfil"><mat-icon>person</mat-icon>Mi perfil</a>
          <button mat-menu-item (click)="auth.logout()"><mat-icon>logout</mat-icon>Cerrar sesión</button>
        </mat-menu>
      </mat-toolbar>
      <main class="content"><router-outlet /></main>
    </mat-sidenav-content>
  </mat-sidenav-container>`,
})
export class Shell {
  auth = inject(AuthService);
  mobile = toSignal(inject(BreakpointObserver).observe('(max-width: 900px)').pipe(map(r => r.matches)), { initialValue: false });
  menu = computed(() => MENU.filter(m => m.roles.includes(this.auth.role()!)));
  roleLabel = computed(() => ROLE[this.auth.role() ?? '']);
}
