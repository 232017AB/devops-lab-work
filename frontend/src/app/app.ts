import { Component, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { FEATURES, Feature, SAMPLE_STUDENT } from './feature-schema';
import { PredictionService, PredictionResponse } from './prediction.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  readonly fields = FEATURES;
  // Only the GitHub Pages build is static; localhost, Docker and AWS EC2 all have the APIs
  readonly deployedStatic = window.location.hostname.endsWith('.github.io');

  values: Record<string, string | number | null> = {};
  // Signals so async HTTP results re-render (Angular 21 is zoneless by default)
  readonly loading = signal(false);
  readonly error = signal('');
  readonly result = signal<PredictionResponse | null>(null);
  readonly flaskMessage = signal('');

  private api = inject(PredictionService);

  constructor() {
    this.reset();
  }

  trackField(_index: number, field: Feature) {
    return field.name;
  }

  /** Lab 13 Section 4: simple GET request proving Angular <-> Flask connectivity. */
  getFlaskMessage() {
    this.api.hello().subscribe({
      next: (response) => this.flaskMessage.set(response.message),
      error: (err) => {
        console.error('Backend connection failed:', err);
        this.flaskMessage.set('Unable to connect to Flask backend!');
      },
    });
  }

  loadSample() {
    this.error.set('');
    this.result.set(null);
    for (const field of this.fields) {
      this.values[field.name] = SAMPLE_STUDENT[field.name] ?? null;
    }
  }

  reset() {
    this.error.set('');
    this.result.set(null);
    for (const field of this.fields) {
      this.values[field.name] = null;
    }
  }

  isInSet(index: number): boolean {
    return this.result()?.prediction_set_indices.includes(index) ?? false;
  }

  submit() {
    this.error.set('');
    this.result.set(null);

    if (this.deployedStatic) {
      this.error.set('Static GitHub Pages demo: start Angular + Flask locally for predictions.');
      return;
    }

    const payload: Record<string, string | number | null> = {};
    for (const field of this.fields) {
      const value = this.values[field.name];
      if (value === null || value === '') {
        if (field.required) {
          this.error.set(`Enter a value for ${field.label}`);
          return;
        }
        payload[field.name] = null;
        continue;
      }
      if (field.kind === 'number') {
        const numeric = Number(value);
        if (!Number.isFinite(numeric)) {
          this.error.set(`Invalid number for ${field.label}`);
          return;
        }
        if (
          (field.min !== undefined && numeric < field.min) ||
          (field.max !== undefined && numeric > field.max)
        ) {
          this.error.set(`Out-of-range value for ${field.label} (${field.min}..${field.max})`);
          return;
        }
        payload[field.name] = numeric;
      } else {
        payload[field.name] = String(value);
      }
    }

    if (payload['G2'] !== null && payload['G1'] === null) {
      this.error.set('G2 can only be used together with G1.');
      return;
    }

    this.loading.set(true);
    this.api.predict(payload).subscribe({
      next: (result) => {
        this.result.set(result);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(`API error ${err.status || ''}: ` +
          (err.error?.detail || err.error?.error || err.message || 'Check Flask terminal'));
        this.loading.set(false);
      },
    });
  }
}
