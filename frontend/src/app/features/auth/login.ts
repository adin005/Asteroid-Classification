import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/api.service';

@Component({
  selector: 'app-login',
  imports: [FormsModule, RouterLink],
  template: `
    <section class="card narrow">
      <h1>Sign in</h1>
      @if (expired) { <p class="notice">Your session expired. Please sign in again.</p> }
      <form (ngSubmit)="submit()" data-testid="login-form">
        <label>Email <input name="email" type="email" autocomplete="email" [(ngModel)]="email" required /></label>
        <label>Password <input name="password" type="password" autocomplete="current-password" [(ngModel)]="password" required /></label>
        <button type="submit" [disabled]="busy()">{{ busy() ? 'Signing in…' : 'Sign in' }}</button>
      </form>
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
      <p>No account? <a routerLink="/register">Create one</a></p>
    </section>
  `,
})
export class Login {
  private auth = inject(AuthService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  email = '';
  password = '';
  busy = signal(false);
  error = signal('');
  readonly expired = this.route.snapshot.queryParamMap.has('expired');

  submit(): void {
    this.busy.set(true);
    this.error.set('');
    this.auth.login(this.email, this.password).subscribe({
      next: () => void this.router.navigateByUrl(this.route.snapshot.queryParamMap.get('next') ?? '/predict'),
      error: (e: unknown) => {
        this.error.set(errorMessage(e));
        this.busy.set(false);
      },
    });
  }
}
