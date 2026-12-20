import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/api.service';

@Component({
  selector: 'app-register',
  imports: [FormsModule, RouterLink],
  template: `
    <section class="card narrow">
      <h1>Create account</h1>
      <form (ngSubmit)="submit()" data-testid="register-form">
        <label>Name <input name="name" autocomplete="name" [(ngModel)]="name" required /></label>
        <label>Email <input name="email" type="email" autocomplete="email" [(ngModel)]="email" required /></label>
        <label>Password (min 8) <input name="password" type="password" autocomplete="new-password" [(ngModel)]="password" required minlength="8" /></label>
        <button type="submit" [disabled]="busy()">{{ busy() ? 'Creating…' : 'Create account' }}</button>
      </form>
      @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
      <p>Already registered? <a routerLink="/login">Sign in</a></p>
    </section>
  `,
})
export class Register {
  private auth = inject(AuthService);
  private router = inject(Router);
  name = '';
  email = '';
  password = '';
  busy = signal(false);
  error = signal('');

  submit(): void {
    this.busy.set(true);
    this.error.set('');
    this.auth.register(this.name, this.email, this.password).subscribe({
      next: () => void this.router.navigateByUrl('/predict'),
      error: (e: unknown) => {
        this.error.set(errorMessage(e));
        this.busy.set(false);
      },
    });
  }
}
