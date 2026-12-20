import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Asteroid, Health, Page, Prediction, Stability } from './models';
import { apiBaseUrl } from './runtime-config';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);

  health(): Observable<Health> {
    return this.http.get<Health>(`${apiBaseUrl()}/health`);
  }

  asteroids(opts: { search?: string; status?: string; page?: number; limit?: number }): Observable<Page<Asteroid>> {
    let params = new HttpParams();
    for (const [k, v] of Object.entries(opts)) {
      if (v !== undefined && v !== '') params = params.set(k, String(v));
    }
    return this.http.get<Page<Asteroid>>(`${apiBaseUrl()}/asteroids`, { params });
  }

  asteroid(id: number): Observable<{ data: Asteroid }> {
    return this.http.get<{ data: Asteroid }>(`${apiBaseUrl()}/asteroids/${id}`);
  }

  stability(id: number, sigmaH: number): Observable<{ stability: Stability }> {
    return this.http.post<{ stability: Stability }>(`${apiBaseUrl()}/asteroids/${id}/stability`, { sigma_H: sigmaH });
  }

  predict(payload: Record<string, number | string | null>): Observable<{ data: Prediction }> {
    return this.http.post<{ data: Prediction }>(`${apiBaseUrl()}/predictions`, payload);
  }

  predictions(): Observable<{ data: Prediction[] }> {
    return this.http.get<{ data: Prediction[] }>(`${apiBaseUrl()}/predictions`);
  }
}

/** Human-readable message from an HttpErrorResponse-like value. */
export function errorMessage(err: unknown): string {
  const e = err as { status?: number; error?: { error?: string; details?: Record<string, string> }; message?: string };
  const details = e.error?.details ? ' — ' + Object.entries(e.error.details).map(([k, v]) => `${k}: ${v}`).join('; ') : '';
  if (e.status === 0) return 'Cannot reach the API (is the backend running?)';
  return `${e.error?.error ?? e.message ?? 'Request failed'}${details}`;
}
