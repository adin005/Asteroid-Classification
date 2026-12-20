import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { Predict } from './predict';

describe('Predict', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [Predict],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  it('rejects out-of-range input without calling the API', () => {
    const c = TestBed.createComponent(Predict).componentInstance;
    c.values['albedo'] = 3;
    c.submit();
    expect(c.error()).toContain('Albedo');
    http.expectNone('/api/predictions');
  });

  it('disables moid and H in leakage-free mode and still sends a valid payload', () => {
    const c = TestBed.createComponent(Predict).componentInstance;
    c.mode = 'leakage_free';
    expect(c.isDisabled('moid')).toBe(true);
    expect(c.isDisabled('e')).toBe(false);
    c.values['moid'] = null;
    c.submit();
    const req = http.expectOne('/api/predictions');
    expect(req.request.body.mode).toBe('leakage_free');
    expect(req.request.body.moid).toBe(1);
    req.flush({ data: { id: 1, decision: 'FOLLOW-UP', hazardous_score: 0.4, prediction_set: ['hazardous', 'safe'],
      mode: 'leakage_free', model_version: 'x', created_at: '', input: {}, asteroid_id: null } });
    expect(c.result()?.decision).toBe('FOLLOW-UP');
  });

  it('renders the triage decision', async () => {
    const f = TestBed.createComponent(Predict);
    f.componentInstance.submit();
    http.expectOne('/api/predictions').flush({ data: { id: 7, decision: 'HAZARDOUS', hazardous_score: 0.99,
      prediction_set: ['hazardous'], mode: 'full', model_version: 'ouls-1.0.0', created_at: '', input: {}, asteroid_id: null } });
    await f.whenStable();
    const el = f.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="prediction-result"]')?.textContent).toContain('HAZARDOUS');
  });
});
