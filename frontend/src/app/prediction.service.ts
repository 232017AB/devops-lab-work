import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

/**
 * The browser calls Flask directly on the host's published port 5000 (Lab 13, Section 4).
 * Inside Docker the service name "backend" is NOT resolvable by the browser, so the
 * host name of the page is reused; Flask-CORS allows the Angular origin.
 */
export const API_BASE = `http://${typeof window !== 'undefined' ? window.location.hostname : 'localhost'}:5000`;

export interface PredictionResponse {
  prediction: string;
  class_index: number;
  class_labels: string[];
  probabilities: number[];
  stage: number;
  stage_name: string;
  prediction_set: string[];
  prediction_set_indices: number[];
  set_size: number;
  coverage_target: number;
  conformal_mode: string;
  refer_to_advisor: boolean;
  risk_level: 'high' | 'possible' | 'low';
  task: string;
  model?: string;
  disclaimer?: string;
}

export interface HelloResponse {
  message: string;
  status: string;
}

@Injectable({ providedIn: 'root' })
export class PredictionService {
  private http = inject(HttpClient);

  hello(): Observable<HelloResponse> {
    return this.http.get<HelloResponse>(`${API_BASE}/api/hello`);
  }

  predict(payload: Record<string, string | number | null>): Observable<PredictionResponse> {
    return this.http.post<PredictionResponse>(`${API_BASE}/predict`, payload);
  }
}
