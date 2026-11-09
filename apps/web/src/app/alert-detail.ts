import { Component, computed, input } from '@angular/core';
import { Alert, formatDay, formatNumber, formatScore, formatTime, PRIORITIES, STATUSES } from './dashboard-data';

@Component({
  selector: 'app-alert-detail',
  templateUrl: './alert-detail.html',
  styleUrl: './alert-detail.css',
})
export class AlertDetail {
  readonly alert = input<Alert | null>(null);
  readonly priorities = PRIORITIES;
  readonly statuses = STATUSES;
  readonly formatDay = formatDay;
  readonly formatTime = formatTime;
  readonly formatScore = formatScore;

  readonly facts = computed(() => {
    const facts = this.alert()?.facts;
    return facts ? [
      { label: 'Operaciones', value: formatNumber(facts.operation_count) },
      { label: 'Fuera de horario', value: formatNumber(facts.off_hours_count) },
      { label: 'Volumen asociado', value: `${formatNumber(facts.total_bytes)} B` },
      { label: 'Destinos registrados', value: formatNumber(facts.distinct_destination_count) },
      { label: 'Sin destino', value: formatNumber(facts.missing_destination_count) },
      { label: 'Descargas', value: formatNumber(facts.download_count) },
      { label: 'Subidas web', value: formatNumber(facts.upload_count) },
      { label: 'Copias USB', value: formatNumber(facts.usb_copy_count) },
    ] : [];
  });
}
