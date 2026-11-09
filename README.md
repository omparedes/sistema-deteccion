# Sistema de detección y alerta de posibles fugas de información mediante Isolation Forest

Prototipo de investigación para estudiar actividades de trabajo remoto en Lima. Agrupa operaciones de distintas fuentes en ventanas de una hora y señala actividad atípica para revisión. Los datos son sintéticos y una anomalía no confirma una fuga.

## Arquitectura

```text
CSV sintéticos → ingesta → normalización → 11 características por ventana
                                              ↓
                                 Isolation Forest → alertas
                                              ↓
                            FastAPI + recursos históricos → Angular
```

FastAPI ejecuta inferencias nuevas con el modelo entrenado. Angular muestra los resultados históricos de `run-02`, la trazabilidad y las simulaciones locales. El flujo de persistencia PostgreSQL se verificó por separado. La demostración usa archivos del clon y las simulaciones se mantienen en memoria.

| Ruta | Contenido |
|---|---|
| `apps/web` | Angular, TypeScript, recursos de monitoreo y evidencias |
| `apps/api` | FastAPI y dependencias para ejecución local |
| `services/data_pipeline` | Ingesta, normalización y características de los eventos |
| `services/detection` | Entrenamiento, evaluación, inferencia y alertas |
| `scripts` | Herramientas de procesamiento, inicio y persistencia |
| `packages/contracts` | Contratos JSON de eventos y ventanas |
| `data` | Datos sintéticos y salidas históricas de la primera entrega |
| `demo` | Modelo, recursos verificados, visor y notebooks |
| `docs`, `tests` | Guías, evidencia técnica y comprobaciones |

## Empezar en Windows

Usa Git, PowerShell, **Python 3.13.9**, **Node.js 24.15.0** con npm y Edge o Chrome. Estas versiones corresponden al entorno de referencia. Sigue la [guía de instalación y resolución de problemas](docs/entrega/INICIO-WINDOWS.md).

```powershell
git clone https://github.com/omparedes/sistema-deteccion.git
Set-Location sistema-deteccion
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements-demo.txt
npm.cmd --prefix apps/web ci
```

Inicia la API desde la raíz del clon.

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.api.app.main:app --host 127.0.0.1 --port 8007 --no-access-log
```

En otra terminal, desde la raíz del mismo clon, inicia Angular.

```powershell
npm.cmd --prefix apps/web start -- --host 127.0.0.1 --port 4207
```

Abre el [dashboard local](http://127.0.0.1:4207). En **Laboratorio de detección**, ejecuta los escenarios habitual, inusual y de alto volumen. Las puntuaciones esperadas son 0,372284, 0,717799 y 0,846314, respectivamente. **Trazabilidad de actividades** permite seguir los doce eventos asociados a la alerta de EMP009. **Evidencias y capacitación** contiene fichas, capturas y recorridos guiados. Consulta la [guía de uso](docs/entrega/GUIA-INTEGRANTES.md).

## Entrenamiento, evaluación y pruebas

El modelo oficial está en [demo/hu07](demo/hu07) y usa 200 árboles, `max_samples=512`, `contamination=0.05` y semilla 42. La [guía del motor](services/detection/README.md) explica cómo ajustar las dos configuraciones oficiales con ventanas publicadas, generar alertas e inferir con el artefacto seleccionado. La [guía del pipeline](services/data_pipeline/README.md) describe el procesamiento de los CSV.

Los [notebooks](demo/notebook/README.md) recorren la preparación de datos y el experimento. La evaluación supervisada exacta requiere la referencia sintética reservada. El clon permite reproducir entrenamiento e inferencia, contrastar predicciones congeladas y consultar las métricas agregadas. La [guía de pruebas](docs/entrega/PRUEBAS-LOCALES.md) incluye los comandos para Python, Angular y el navegador.

## Resultados y estado

| Etapa | Resultados |
|---|---|
| HU01–HU03 | 20.000 RAW sintéticos, 19.264 eventos válidos, 378 en cuarentena, 358 duplicados y 2.102 ventanas. Particiones de 1.334, 487 y 281 ventanas. |
| HU04–HU06 | 281 predicciones y 21 alertas. Precision 19,05 %, Recall 66,67 % y F1 29,63 % en prueba. Persistencia verificada previamente. |
| Adelanto de HU07 | Seis secciones y catorce funciones demostrativas. Aceptación académica formal pendiente. |

La prueba sintética contiene seis ventanas positivas y el modelo recuperó cuatro. Las prioridades ayudan a revisar alertas. La validación con actividad empresarial observada sigue pendiente. HU08 y HU09 quedan fuera de la implementación actual.

Consulta los informes de [Sprint 1](docs/sprint-01/SPRINT-01-ACADEMIC-REPORT.md), [Sprint 2](docs/sprint-02/SPRINT-02.md) y [HU07](docs/sprint-03/HU07-ADELANTO.md), el [backlog](docs/proyecto/PRODUCT-BACKLOG-PRELIMINAR.md) y las [evidencias visuales](apps/web/public/evidence).
