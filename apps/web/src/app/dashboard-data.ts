import { HttpClient } from '@angular/common/http';
import { inject, Injectable, InjectionToken } from '@angular/core';

export const PRIORITIES = { high: 'Alta', medium: 'Media', low: 'Baja' } as const;
export const STATUSES = { open: 'Abierta', reviewing: 'En revisión', closed: 'Cerrada' } as const;
export type Priority = keyof typeof PRIORITIES;
export type AlertStatus = keyof typeof STATUSES;

export interface Prediction {
  score: number;
  anomalous: boolean;
}

export interface Alert {
  id: string;
  worker: string;
  start: string;
  end: string;
  score: number;
  priority: Priority;
  status: AlertStatus;
  explanation: string;
  facts: {
    operation_count: number;
    total_bytes: number;
    off_hours_count: number;
    distinct_destination_count: number;
    missing_destination_count: number;
    download_count: number;
    upload_count: number;
    usb_copy_count: number;
  };
}

export interface DashboardSnapshot {
  mode: 'snapshot';
  dataset: string;
  run: string;
  windowCount: number;
  model: { name: string; threshold: number };
  period: { start: string; end: string };
  predictions: Prediction[];
  alerts: Alert[];
}

export const DASHBOARD_URL = new InjectionToken<string>('Fuente HTTP del dashboard', {
  providedIn: 'root',
  factory: () => 'dashboard-snapshot.json',
});

@Injectable({ providedIn: 'root' })
export class DashboardData {
  private readonly http = inject(HttpClient);
  private readonly url = inject(DASHBOARD_URL);

  load() {
    return this.http.get<DashboardSnapshot>(this.url);
  }
}

const lima = { timeZone: 'America/Lima' };
export const formatNumber = new Intl.NumberFormat('es-PE').format;
export const formatScore = new Intl.NumberFormat('es-PE', {
  minimumFractionDigits: 6, maximumFractionDigits: 6,
}).format;
const dayFormat = new Intl.DateTimeFormat('es-PE', {
  ...lima, day: '2-digit', month: 'short', year: 'numeric',
});
const timeFormat = new Intl.DateTimeFormat('es-PE', {
  ...lima, hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});
export const formatDay = (iso: string) => dayFormat.format(new Date(iso));
export const formatTime = (iso: string) => timeFormat.format(new Date(iso));
