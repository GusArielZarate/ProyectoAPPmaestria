import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

type Params = Record<string, string | number | boolean | null | undefined>;

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);

  private params(p?: Params): HttpParams {
    let hp = new HttpParams();
    Object.entries(p ?? {}).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') hp = hp.set(k, String(v));
    });
    return hp;
  }

  get<T>(url: string, params?: Params): Observable<T> { return this.http.get<T>(`/api${url}`, { params: this.params(params) }); }
  post<T>(url: string, body: unknown = {}, params?: Params): Observable<T> {
    return this.http.post<T>(`/api${url}`, body, { params: this.params(params) });
  }
  put<T>(url: string, body: unknown): Observable<T> { return this.http.put<T>(`/api${url}`, body); }
  patch<T>(url: string, body: unknown): Observable<T> { return this.http.patch<T>(`/api${url}`, body); }
  delete<T>(url: string): Observable<T> { return this.http.delete<T>(`/api${url}`); }

  /** Descarga autenticada de archivos (evidencias y reportes). */
  download(url: string, params?: Params, fallbackName = 'archivo'): void {
    this.http.get(`/api${url}`, { params: this.params(params), responseType: 'blob', observe: 'response' })
      .subscribe(res => {
        const cd = res.headers.get('Content-Disposition') ?? '';
        const name = /filename="?([^"]+)"?/.exec(cd)?.[1] ?? fallbackName;
        const blobUrl = URL.createObjectURL(res.body!);
        const a = document.createElement('a');
        a.href = blobUrl;
        a.download = name;
        a.click();
        setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      });
  }
}
