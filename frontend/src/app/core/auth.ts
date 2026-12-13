import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, tap } from 'rxjs';
import { Role, User } from './models';

interface TokenResponse { access_token: string; token_type: string; user: User; }
const TOKEN_KEY = 'maestria_token';
const USER_KEY = 'maestria_user';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private router = inject(Router);
  readonly user = signal<User | null>(JSON.parse(localStorage.getItem(USER_KEY) || 'null'));
  readonly role = computed(() => this.user()?.role ?? null);
  readonly isLoggedIn = computed(() => !!this.user());

  get token(): string | null { return localStorage.getItem(TOKEN_KEY); }

  login(email: string, password: string): Observable<TokenResponse> {
    const body = new URLSearchParams({ username: email, password });
    return this.http.post<TokenResponse>('/api/auth/login', body.toString(), {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    }).pipe(tap(r => this.store(r)));
  }

  register(data: { email: string; password: string; full_name: string; phone?: string }): Observable<TokenResponse> {
    return this.http.post<TokenResponse>('/api/auth/register', data).pipe(tap(r => this.store(r)));
  }

  refreshMe(): void {
    this.http.get<User>('/api/auth/me').subscribe(u => {
      this.user.set(u);
      localStorage.setItem(USER_KEY, JSON.stringify(u));
    });
  }

  logout(): void {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    this.user.set(null);
    this.router.navigateByUrl('/login');
  }

  hasRole(...roles: Role[]): boolean {
    const r = this.role();
    return !!r && roles.includes(r);
  }

  private store(r: TokenResponse): void {
    localStorage.setItem(TOKEN_KEY, r.access_token);
    localStorage.setItem(USER_KEY, JSON.stringify(r.user));
    this.user.set(r.user);
  }
}
