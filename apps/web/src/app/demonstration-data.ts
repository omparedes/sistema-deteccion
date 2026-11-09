import { HttpClient } from '@angular/common/http';
import { computed, inject, Injectable, signal } from '@angular/core';
import { shareReplay } from 'rxjs';
import type { Simulation } from './laboratory';
import type { AlertStatus, Priority } from './dashboard-data';

export type Section = 'monitor' | 'lab' | 'trace' | 'compare' | 'evaluation' | 'evidence';
export const SECTIONS: { id: Section; label: string; icon: string }[] = [
  { id: 'monitor', label: 'Monitoreo de anomalías', icon: '◫' }, { id: 'lab', label: 'Laboratorio de detección', icon: '⌁' },
  { id: 'trace', label: 'Trazabilidad de actividades', icon: '⇢' }, { id: 'compare', label: 'Comparador', icon: '⇄' },
  { id: 'evaluation', label: 'Modelo y evaluación', icon: '▥' }, { id: 'evidence', label: 'Evidencias y capacitación', icon: '▤' },
];
export interface Metrics { precision: number; recall: number; f1: number; confusion: { tn: number; fp: number; fn: number; tp: number } }
export interface Evaluation { windows: number; anomalies: number; metrics: Metrics }
export interface Configuration extends Evaluation {
  name: string; selected: boolean; threshold: number; effective_max_samples: number;
  parameters: { n_estimators: number; max_samples: number | string; contamination: number | string; random_state: number };
}
export interface Overview {
  origin: string; configurations: Configuration[]; test: Evaluation; selected: string;
  partitions: { train: number; validation: number; test: number };
  quality: { raw_received: number; normalized_valid: number; quarantine: number; exact_duplicates: number };
  feature_columns: string[];
}
export interface HistoricalWindow {
  id: string; worker: string; start: string; end: string; features: Record<string, number>;
  score: number; threshold: number; classification: 'normal' | 'anomalous'; priority: Priority | null;
  alert_id: string | null; status: AlertStatus | null; origin: 'historical';
}
export interface TraceEvent {
  id: string; source_id: string; source: string; timestamp: string; operation: string; bytes: number;
  destination: string | null; off_hours: boolean; raw_reference: string; raw_available: boolean;
  raw_file: string | null; raw_row: number | null; raw: Record<string, string> | null;
}
export interface Trace {
  alert: { alert_id: string; user_id: string; window_start: string; window_end: string; anomaly_score: number;
    threshold: number; classification: string; severity: Priority; status: AlertStatus; explanation: string };
  window_id: string; features: Record<string, number>; feature_columns: string[]; events: TraceEvent[];
  membership_verified: boolean; raw_available: boolean; origin: string;
}
export interface Profile {
  worker: string; window_count: number; scored_count: number; anomaly_count: number;
  median: Record<string, number>; training_median: Record<string, number>; training_windows: number;
  windows: { id: string; start: string; end: string; partition: string; features: Record<string, number>; detection: HistoricalWindow | null }[];
}

@Injectable({ providedIn: 'root' })
export class DemoData {
  private readonly http = inject(HttpClient);
  readonly overview = this.http.get<Overview>('/api/demo/overview').pipe(shareReplay(1));
  readonly windows = this.http.get<HistoricalWindow[]>('/api/demo/windows').pipe(shareReplay(1));
  trace(id: string) { return this.http.get<Trace>(`/api/demo/trace/${encodeURIComponent(id)}`); }
  profile(worker: string) { return this.http.get<Profile>(`/api/demo/profile/${encodeURIComponent(worker)}`); }
}

@Injectable({ providedIn: 'root' })
export class DemoState {
  readonly active = signal<Section>('monitor');
  readonly traceId = signal<string | null>(null);
  readonly simulations = signal<Simulation[]>([]);
  readonly latest = computed(() => this.simulations().at(-1) ?? null);
  readonly tour = signal<3 | 10 | null>(null);
  readonly tourIndex = signal(0);
  readonly tourSteps = computed(() => this.tour() === 3 ? [
    { section: 'monitor' as Section, text: '0:00–0:30 · Identifica el conjunto de prueba y sus 21 alertas.' },
    { section: 'lab' as Section, text: '0:30–1:30 · Analiza Actividad habitual y Actividad inusual con la API.' },
    { section: 'trace' as Section, text: '1:30–2:30 · Recorre la alerta de EMP009 y sus eventos verificados.' },
    { section: 'evidence' as Section, text: '2:30–3:00 · Muestra la ficha y las limitaciones de interpretación.' },
  ] : [
    { section: 'evaluation' as Section, text: '0:00–2:00 · Problema, datos sintéticos, ventanas y separación temporal.' },
    { section: 'evaluation' as Section, text: '2:00–4:00 · Configuraciones, selección por validación y evaluación final.' },
    { section: 'monitor' as Section, text: '4:00–5:00 · Predicciones de prueba y registro de alertas.' },
    { section: 'lab' as Section, text: '5:00–6:30 · Ejecuta inferencias normal y anómala.' },
    { section: 'trace' as Section, text: '6:30–8:00 · Fuente, evento, ventana y alerta de EMP009.' },
    { section: 'compare' as Section, text: '8:00–9:00 · Compara dos actividades y el perfil descriptivo.' },
    { section: 'evidence' as Section, text: '9:00–10:00 · Limitaciones, ficha, evaluación futura y preguntas.' },
  ]);
  add(result: Simulation) {
    this.simulations.update((items) => [...items, result].slice(-20));
  }
  showTrace(alertId: string) { this.traceId.set(alertId); this.active.set('trace'); }
  beginTour(minutes: 3 | 10) { this.tour.set(minutes); this.tourIndex.set(0); this.active.set(this.tourSteps()[0].section); }
  moveTour(delta: number) {
    const next = Math.max(0, Math.min(this.tourSteps().length - 1, this.tourIndex() + delta));
    this.tourIndex.set(next); this.active.set(this.tourSteps()[next].section);
  }
}
