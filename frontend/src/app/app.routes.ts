import { Routes } from '@angular/router';
import { authGuard, roleGuard } from './core/guards';
import { Shell } from './layout/shell';

const STAFF = ['admin', 'coordinator', 'tutor'] as const;
const MANAGERS = ['admin', 'coordinator'] as const;

export const routes: Routes = [
  { path: 'login', loadComponent: () => import('./pages/login').then(m => m.LoginPage) },
  { path: 'registro', loadComponent: () => import('./pages/register').then(m => m.RegisterPage) },
  {
    path: '', component: Shell, canActivate: [authGuard], children: [
      { path: '', pathMatch: 'full', redirectTo: 'inicio' },
      { path: 'inicio', loadComponent: () => import('./pages/home').then(m => m.HomePage) },
      { path: 'programas', canActivate: [roleGuard(...MANAGERS)], loadComponent: () => import('./pages/programs').then(m => m.ProgramsPage) },
      { path: 'cursos', canActivate: [roleGuard(...MANAGERS)], loadComponent: () => import('./pages/courses').then(m => m.CoursesPage) },
      { path: 'postulantes', canActivate: [roleGuard(...STAFF)], loadComponent: () => import('./pages/enrollments').then(m => m.EnrollmentsPage) },
      { path: 'inscripciones/:id', loadComponent: () => import('./pages/enrollment-detail').then(m => m.EnrollmentDetailPage) },
      { path: 'evidencias', canActivate: [roleGuard(...STAFF)], loadComponent: () => import('./pages/evidences').then(m => m.EvidencesPage) },
      { path: 'seguimientos', canActivate: [roleGuard(...STAFF)], loadComponent: () => import('./pages/followups').then(m => m.FollowupsPage) },
      { path: 'reportes', canActivate: [roleGuard(...STAFF)], loadComponent: () => import('./pages/reports').then(m => m.ReportsPage) },
      { path: 'auditoria', canActivate: [roleGuard(...MANAGERS)], loadComponent: () => import('./pages/audit').then(m => m.AuditPage) },
      { path: 'usuarios', canActivate: [roleGuard('admin')], loadComponent: () => import('./pages/users').then(m => m.UsersPage) },
      { path: 'configuracion', canActivate: [roleGuard(...MANAGERS)], loadComponent: () => import('./pages/settings').then(m => m.SettingsPage) },
      { path: 'perfil', loadComponent: () => import('./pages/profile').then(m => m.ProfilePage) },
      { path: 'notificaciones', loadComponent: () => import('./pages/notifications').then(m => m.NotificationsPage) },
    ],
  },
  { path: '**', redirectTo: '' },
];
