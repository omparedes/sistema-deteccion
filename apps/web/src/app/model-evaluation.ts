import { Component, inject, signal } from '@angular/core';
import { DemoData, Overview } from './demonstration-data';
import { formatNumber, formatScore } from './dashboard-data';

@Component({ selector: 'app-model-evaluation', templateUrl: './model-evaluation.html', styleUrl: './demo-panels.css' })
export class ModelEvaluation {
  protected readonly tab = signal('experiment');
  protected readonly overview = signal<Overview | null>(null);
  protected readonly failed = signal(false);
  protected readonly formatNumber = formatNumber;
  protected readonly formatScore = formatScore;
  protected readonly percent = (value: number) => new Intl.NumberFormat('es-PE', { style: 'percent', maximumFractionDigits: 2 }).format(value);
  protected readonly parameters = [
    { key: 'n_estimators', label: 'Árboles', text: 'Cantidad de árboles de aislamiento. Más árboles pueden estabilizar la puntuación y aumentan el trabajo de inferencia.' },
    { key: 'max_samples', label: 'Muestras por árbol', text: 'Cada árbol aprende de una submuestra del entrenamiento. La base usó auto, con 256 muestras efectivas; la alternativa usó 512.' },
    { key: 'contamination', label: 'Contaminación', text: 'Define cómo se fija el umbral a partir del entrenamiento. El valor 0,05 no es una probabilidad de fuga ni la tasa real de incidentes.' },
    { key: 'random_state', label: 'Semilla', text: 'La semilla 42 permite repetir el experimento con los mismos datos y versiones. En inferencia se utiliza el bosque guardado.' },
    { key: 'threshold', label: 'Umbral', text: 'La puntuación mostrada es −score_samples. Una puntuación estrictamente mayor que −offset_ se clasifica como anómala.' },
  ];
  constructor() { inject(DemoData).overview.subscribe({ next: (data) => this.overview.set(data), error: () => this.failed.set(true) }); }
}
