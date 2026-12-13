import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { MatSnackBar } from '@angular/material/snack-bar';
import { catchError, throwError } from 'rxjs';
import { AuthService } from './auth';

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const token = auth.token;
  if (token && req.url.startsWith('/api')) {
    req = req.clone({ setHeaders: { Authorization: `Bearer ${token}` } });
  }
  return next(req);
};

/** Muestra los errores de la API (validaciones, permisos, conflictos) de forma uniforme. */
export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const snack = inject(MatSnackBar);
  const auth = inject(AuthService);
  return next(req).pipe(catchError((err: HttpErrorResponse) => {
    if (err.status === 401 && !req.url.endsWith('/auth/login')) {
      auth.logout();
    }
    let msg = 'Error de comunicación con el servidor';
    const body = err.error;
    if (body && typeof body === 'object' && 'detail' in body) {
      msg = typeof body.detail === 'string' ? body.detail : 'Datos inválidos';
      if (Array.isArray(body.errors) && body.errors.length) {
        msg += ': ' + body.errors.map((e: { campo: string; mensaje: string }) => `${e.campo} ${e.mensaje}`).join('; ');
      }
    } else if (err.status === 0) {
      msg = 'No se pudo conectar con el servidor';
    }
    snack.open(msg, 'Cerrar', { duration: 6000, panelClass: 'snack-error' });
    return throwError(() => err);
  }));
};
