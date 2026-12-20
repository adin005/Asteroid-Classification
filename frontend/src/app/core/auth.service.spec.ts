import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { AuthService } from './auth.service';

describe('AuthService', () => {
  let service: AuthService;
  let http: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(AuthService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('stores the token and user after login', () => {
    service.login('a@b.co', 'secret123').subscribe();
    const req = http.expectOne('/api/auth/login');
    expect(req.request.method).toBe('POST');
    req.flush({ token: 'abc', user: { id: 1, name: 'A', email: 'a@b.co', created_at: '' } });
    expect(service.isLoggedIn()).toBe(true);
    expect(service.token()).toBe('abc');
    expect(service.user()?.name).toBe('A');
    expect(localStorage.getItem('pha.token')).toBe('abc');
  });

  it('clears everything on logout', () => {
    service.register('A', 'a@b.co', 'secret123').subscribe();
    http.expectOne('/api/auth/register').flush({ token: 't', user: { id: 1, name: 'A', email: 'a@b.co', created_at: '' } });
    service.logout();
    http.expectOne('/api/auth/logout').flush(null);
    expect(service.isLoggedIn()).toBe(false);
    expect(localStorage.getItem('pha.token')).toBeNull();
  });
});
