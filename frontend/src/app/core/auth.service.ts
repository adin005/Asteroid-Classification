import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';
import { AuthResponse, User } from './models';
import { apiBaseUrl } from './runtime-config';

const TOKEN_KEY = 'pha.token';
const USER_KEY = 'pha.user';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private readonly tokenSig = signal<string | null>(localStorage.getItem(TOKEN_KEY));
  private readonly userSig = signal<User | null>(readUser());

  readonly user = this.userSig.asReadonly();
  readonly isLoggedIn = computed(() => this.tokenSig() !== null);

  token(): string | null {
    return this.tokenSig();
  }

  login(email: string, password: string): Observable<AuthResponse> {
    return this.http
      .post<AuthResponse>(`${apiBaseUrl()}/auth/login`, { email, password })
      .pipe(tap((res) => this.store(res)));
  }

  register(name: string, email: string, password: string): Observable<AuthResponse> {
    return this.http
      .post<AuthResponse>(`${apiBaseUrl()}/auth/register`, { name, email, password })
      .pipe(tap((res) => this.store(res)));
  }

  logout(): void {
    if (this.tokenSig()) {
      this.http.post(`${apiBaseUrl()}/auth/logout`, {}).subscribe({ error: () => undefined });
    }
    this.clear();
  }

  clear(): void {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    this.tokenSig.set(null);
    this.userSig.set(null);
  }

  private store(res: AuthResponse): void {
    localStorage.setItem(TOKEN_KEY, res.token);
    localStorage.setItem(USER_KEY, JSON.stringify(res.user));
    this.tokenSig.set(res.token);
    this.userSig.set(res.user);
  }
}

function readUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}
