import { Component, OnInit, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { ApiService } from './core/api.service';
import { AuthService } from './core/auth.service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './app.html',
})
export class App implements OnInit {
  readonly auth = inject(AuthService);
  private api = inject(ApiService);
  private router = inject(Router);
  readonly apiStatus = signal<'checking' | 'ok' | 'degraded' | 'offline'>('checking');

  ngOnInit(): void {
    this.api.health().subscribe({
      next: (h) => this.apiStatus.set(h.status === 'ok' ? 'ok' : 'degraded'),
      error: (e: { status?: number }) => this.apiStatus.set(e.status === 503 ? 'degraded' : 'offline'),
    });
  }

  logout(): void {
    this.auth.logout();
    void this.router.navigateByUrl('/catalog');
  }
}
