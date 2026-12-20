import { Component, inject, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService, errorMessage } from '../../core/api.service';
import { Mode, Prediction } from '../../core/models';
import { StatusBadge } from '../catalog/status-badge';
import { EXAMPLE_HAZARDOUS, FEATURES } from '../feature-schema';

@Component({
  selector: 'app-predict',
  imports: [FormsModule, DecimalPipe, StatusBadge],
  templateUrl: './predict.html',
})
export class Predict {
  private api = inject(ApiService);
  readonly fields = FEATURES;
  values: Record<string, number | string | null> = { ...EXAMPLE_HAZARDOUS };
  mode: Mode = 'full';
  asteroidId: number | null = null;
  loading = signal(false);
  error = signal('');
  result = signal<Prediction | null>(null);

  constructor() {
    const state = inject(Router).currentNavigation()?.extras.state as
      | { asteroidId?: number; features?: Record<string, number | null> }
      | undefined;
    if (state?.features) {
      for (const f of this.fields) this.values[f.name] = state.features[f.name] ?? null;
      this.asteroidId = state.asteroidId ?? null;
    }
  }

  isDisabled(name: string): boolean {
    return this.mode === 'leakage_free' && this.fields.some((f) => f.name === name && f.leaky);
  }

  /** Client-side checks mirror the PHP validator; the server re-validates everything. */
  validate(): Record<string, number | string | null> | null {
    const payload: Record<string, number | string | null> = { mode: this.mode };
    for (const field of this.fields) {
      const raw = this.values[field.name];
      if (raw === null || raw === undefined || raw === '') {
        if (field.required && !this.isDisabled(field.name)) {
          this.error.set(`Enter a value for ${field.label}`);
          return null;
        }
        payload[field.name] = null;
        continue;
      }
      const n = Number(raw);
      if (!Number.isFinite(n)) {
        this.error.set(`Invalid number for ${field.label}`);
        return null;
      }
      if ((field.min !== undefined && n < field.min) || (field.max !== undefined && n > field.max)) {
        this.error.set(`Out-of-range value for ${field.label}`);
        return null;
      }
      payload[field.name] = n;
    }
    if (this.asteroidId !== null) payload['asteroid_id'] = this.asteroidId;
    return payload;
  }

  submit(): void {
    this.error.set('');
    this.result.set(null);
    const payload = this.validate();
    if (!payload) return;
    // the leakage-free model ignores moid and H, but the API schema still needs numbers
    if (this.mode === 'leakage_free') {
      payload['moid'] ??= 1;
      payload['H'] ??= 30;
    }
    this.loading.set(true);
    this.api.predict(payload).subscribe({
      next: (res) => {
        this.result.set(res.data);
        this.loading.set(false);
      },
      error: (e: unknown) => {
        this.error.set(errorMessage(e));
        this.loading.set(false);
      },
    });
  }
}
