import { Component, input } from '@angular/core';

@Component({
  selector: 'app-status-badge',
  template: `<span class="badge" [class]="'badge ' + cls()">{{ text() }}</span>`,
})
export class StatusBadge {
  readonly status = input.required<string>();

  cls(): string {
    switch (this.status()) {
      case 'FRAGILE':
      case 'FOLLOW-UP':
        return 'warn';
      case 'STABLE-PHA':
      case 'HAZARDOUS':
        return 'danger';
      default:
        return 'ok';
    }
  }

  text(): string {
    return this.status().replace('STABLE-NON-PHA', 'STABLE · NOT PHA').replace('STABLE-PHA', 'STABLE · PHA');
  }
}
