import { TestBed } from '@angular/core/testing';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { ApiService, errorMessage } from './api.service';
import { authInterceptor } from './auth.interceptor';

describe('ApiService', () => {
  let api: ApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem('pha.token', 'tok123');
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(withInterceptors([authInterceptor])), provideHttpClientTesting()],
    });
    api = TestBed.inject(ApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('builds catalogue query params and skips empty ones', () => {
    api.asteroids({ search: 'eros', status: '', page: 2, limit: 15 }).subscribe();
    const req = http.expectOne((r) => r.url === '/api/asteroids');
    expect(req.request.params.get('search')).toBe('eros');
    expect(req.request.params.has('status')).toBe(false);
    expect(req.request.params.get('page')).toBe('2');
    req.flush({ data: [], page: 2, limit: 15, total: 0 });
  });

  it('attaches the bearer token to prediction requests', () => {
    api.predict({ mode: 'full' }).subscribe({ error: () => undefined });
    const req = http.expectOne('/api/predictions');
    expect(req.request.headers.get('Authorization')).toBe('Bearer tok123');
    req.flush({ data: {} });
  });

  it('formats API errors with field details', () => {
    expect(errorMessage({ status: 422, error: { error: 'Validation failed', details: { moid: 'required' } } }))
      .toBe('Validation failed — moid: required');
    expect(errorMessage({ status: 0 })).toContain('Cannot reach the API');
  });
});
