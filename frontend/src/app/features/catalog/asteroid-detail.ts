import { Component, OnInit, inject, input, signal } from '@angular/core';
import { DecimalPipe, PercentPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService, errorMessage } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Asteroid, Stability } from '../../core/models';
import { StatusBadge } from './status-badge';

@Component({
  selector: 'app-asteroid-detail',
  imports: [DecimalPipe, PercentPipe, FormsModule, RouterLink, StatusBadge],
  template: `
    <a routerLink="/catalog">← Back to catalogue</a>
    @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
    @if (asteroid(); as a) {
      <section class="card">
        <h1>{{ a.name }}</h1>
        <p>
          <app-status-badge [status]="a.label_status" />
          Catalogue PHA: <strong>{{ a.pha ? 'Yes' : 'No' }}</strong> · Class {{ a.orbit_class }} ·
          p(PHA) {{ a.p_pha === null ? '–' : (a.p_pha | number: '1.3-3') }}
        </p>
        <div class="grid">
          @for (k of keys; track k) {
            <div class="kv"><span>{{ k }}</span><strong>{{ fmt(a.elements[k]) }}</strong></div>
          }
        </div>
      </section>

      <section class="card">
        <h2>Re-run label-stability Monte-Carlo</h2>
        <p class="muted">The ML service re-samples this orbit 1024 times from its catalogued 1σ uncertainties,
          recomputes the Earth MOID each time and applies the PHA rule (MOID ≤ 0.05 AU and H ≤ 22).</p>
        <label class="inline">Assumed σ<sub>H</sub> (mag)
          <input type="number" step="0.05" min="0" max="2" name="sigmaH" [(ngModel)]="sigmaH" />
        </label>
        <button type="button" (click)="runStability(a.id)" [disabled]="busy()">{{ busy() ? 'Sampling…' : 'Run' }}</button>
        @if (stability(); as s) {
          <div class="result" data-testid="stability-result">
            <p><app-status-badge [status]="s.label_status" /> P(PHA) = <strong>{{ s.p_pha | percent: '1.1-1' }}</strong></p>
            <p>MOID 90% band: {{ s.moid_p05_au | number: '1.5-5' }} – {{ s.moid_p95_au | number: '1.5-5' }} AU ·
              P(MOID ≤ 0.05) = {{ s.p_moid_le_limit | percent: '1.1-1' }} · P(H ≤ 22) = {{ s.p_h_le_limit | percent: '1.1-1' }}</p>
          </div>
        }
        <p><button type="button" class="secondary" (click)="predictThis(a)">Send to the conformal classifier →</button></p>
      </section>
    }
  `,
})
export class AsteroidDetail implements OnInit {
  readonly id = input.required<string>();
  private api = inject(ApiService);
  private auth = inject(AuthService);
  private router = inject(Router);
  asteroid = signal<Asteroid | null>(null);
  stability = signal<Stability | null>(null);
  error = signal('');
  busy = signal(false);
  sigmaH = 0.3;
  readonly keys = ['e', 'a', 'q', 'i', 'om', 'w', 'H', 'moid', 'diameter', 'albedo', 'sigma_e', 'sigma_q', 'sigma_i'];

  ngOnInit(): void {
    this.api.asteroid(Number(this.id())).subscribe({
      next: (r) => this.asteroid.set(r.data),
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  fmt(v: number | null | undefined): string {
    if (v === null || v === undefined) return '–';
    return Math.abs(v) < 1e-3 && v !== 0 ? v.toExponential(2) : v.toPrecision(6);
  }

  runStability(id: number): void {
    this.busy.set(true);
    this.error.set('');
    this.api.stability(id, this.sigmaH).subscribe({
      next: (r) => {
        this.stability.set(r.stability);
        this.busy.set(false);
      },
      error: (e: unknown) => {
        this.error.set(errorMessage(e));
        this.busy.set(false);
      },
    });
  }

  predictThis(a: Asteroid): void {
    const state = { asteroidId: a.id, features: a.elements };
    void this.router.navigate([this.auth.isLoggedIn() ? '/predict' : '/login'], {
      state,
      queryParams: this.auth.isLoggedIn() ? {} : { next: '/predict' },
    });
  }
}
