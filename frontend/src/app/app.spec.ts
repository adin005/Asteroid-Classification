import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { App } from './app';

describe('App shell', () => {
  beforeEach(async () => {
    localStorage.clear();
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
  });

  it('shows API health and the sign-in link when logged out', async () => {
    const f = TestBed.createComponent(App);
    f.detectChanges();
    TestBed.inject(HttpTestingController).expectOne('/api/health')
      .flush({ status: 'ok', version: '1', database: 'ok', catalog_size: 3, ml_service: 'ok' });
    await f.whenStable();
    const el = f.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="api-status"]')?.textContent).toContain('ok');
    expect(el.textContent).toContain('Sign in');
  });
});
