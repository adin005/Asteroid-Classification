import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { ApiService, errorMessage } from '../../core/api.service';
import { Prediction } from '../../core/models';
import { StatusBadge } from '../catalog/status-badge';

@Component({
  selector: 'app-history',
  imports: [DatePipe, DecimalPipe, StatusBadge],
  template: `
    <section class="card">
      <h1>My predictions</h1>
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
      <table data-testid="history-table">
        <thead><tr><th>#</th><th>When</th><th>Model</th><th>Score</th><th>Decision</th><th>Asteroid</th></tr></thead>
        <tbody>
          @for (p of rows(); track p.id) {
            <tr>
              <td>{{ p.id }}</td>
              <td>{{ p.created_at | date: 'medium' }}</td>
              <td>{{ p.mode }}</td>
              <td>{{ p.hazardous_score | number: '1.4-4' }}</td>
              <td><app-status-badge [status]="p.decision" /></td>
              <td>{{ p.asteroid_id ?? '–' }}</td>
            </tr>
          } @empty {
            <tr><td colspan="6">No predictions yet.</td></tr>
          }
        </tbody>
      </table>
    </section>
  `,
})
export class History implements OnInit {
  private api = inject(ApiService);
  rows = signal<Prediction[]>([]);
  error = signal('');

  ngOnInit(): void {
    this.api.predictions().subscribe({
      next: (r) => this.rows.set(r.data),
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }
}
