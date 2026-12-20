import { Component, OnInit, inject, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService, errorMessage } from '../../core/api.service';
import { Asteroid } from '../../core/models';
import { StatusBadge } from './status-badge';

@Component({
  selector: 'app-catalog-list',
  imports: [FormsModule, RouterLink, DecimalPipe, StatusBadge],
  template: `
    <section class="card">
      <h1>Asteroid catalogue</h1>
      <p class="muted">
        A sample of the NASA/JPL Small-Body Database. <strong>p(PHA)</strong> is our novelty: the probability that the
        object's hazardous label holds once its own catalogued orbit uncertainty is taken into account.
      </p>
      <form class="filters" (ngSubmit)="load(1)">
        <input name="search" placeholder="Search by name or designation" [(ngModel)]="search" aria-label="Search" />
        <select name="status" [(ngModel)]="status" (ngModelChange)="load(1)" aria-label="Filter">
          <option value="">All</option>
          <option value="fragile">Fragile labels</option>
          <option value="pha">Catalogue PHAs</option>
          <option value="neo">Near-Earth objects</option>
          <option value="stable">Stable labels</option>
        </select>
        <button type="submit">Search</button>
      </form>
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
      <table data-testid="catalog-table">
        <thead><tr><th>Name</th><th>Class</th><th>Catalogue PHA</th><th>p(PHA)</th><th>Label</th></tr></thead>
        <tbody>
          @for (a of rows(); track a.id) {
            <tr>
              <td><a [routerLink]="['/catalog', a.id]">{{ a.name }}</a></td>
              <td>{{ a.orbit_class }}</td>
              <td>{{ a.pha ? 'Yes' : 'No' }}</td>
              <td>{{ a.p_pha === null ? '–' : (a.p_pha | number: '1.2-2') }}</td>
              <td><app-status-badge [status]="a.label_status" /></td>
            </tr>
          } @empty {
            <tr><td colspan="5">{{ loading() ? 'Loading…' : 'No asteroids match.' }}</td></tr>
          }
        </tbody>
      </table>
      <div class="pager">
        <button type="button" (click)="load(page() - 1)" [disabled]="page() <= 1">Previous</button>
        <span>Page {{ page() }} of {{ pages() }} · {{ total() }} objects</span>
        <button type="button" (click)="load(page() + 1)" [disabled]="page() >= pages()">Next</button>
      </div>
    </section>
  `,
})
export class CatalogList implements OnInit {
  private api = inject(ApiService);
  search = '';
  status = '';
  rows = signal<Asteroid[]>([]);
  page = signal(1);
  total = signal(0);
  pages = signal(1);
  loading = signal(false);
  error = signal('');
  private readonly limit = 15;

  ngOnInit(): void {
    this.load(1);
  }

  load(page: number): void {
    this.loading.set(true);
    this.error.set('');
    this.api.asteroids({ search: this.search, status: this.status, page, limit: this.limit }).subscribe({
      next: (res) => {
        this.rows.set(res.data);
        this.page.set(res.page);
        this.total.set(res.total);
        this.pages.set(Math.max(1, Math.ceil(res.total / res.limit)));
        this.loading.set(false);
      },
      error: (e: unknown) => {
        this.error.set(errorMessage(e));
        this.loading.set(false);
      },
    });
  }
}
