import { TestBed } from '@angular/core/testing';
import { StatusBadge } from './status-badge';

describe('StatusBadge', () => {
  it.each([
    ['FRAGILE', 'warn'],
    ['FOLLOW-UP', 'warn'],
    ['HAZARDOUS', 'danger'],
    ['STABLE-PHA', 'danger'],
    ['SAFE', 'ok'],
    ['STABLE-NON-PHA', 'ok'],
  ])('%s -> %s', async (status, cls) => {
    const f = TestBed.createComponent(StatusBadge);
    f.componentRef.setInput('status', status);
    await f.whenStable();
    expect((f.nativeElement as HTMLElement).querySelector('span')?.className).toContain(cls);
  });
});
