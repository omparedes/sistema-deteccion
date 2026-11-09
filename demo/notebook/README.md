# Notebooks de demostración

Abre los notebooks en VS Code con Python y Jupyter o en JupyterLab. Usa el entorno de la [guía Windows](../../docs/entrega/INICIO-WINDOWS.md). Si el editor solicita un kernel, instala `ipykernel` en ese entorno desde la raíz del clon.

```powershell
.\.venv\Scripts\python.exe -m pip install ipykernel
```

Selecciona `.venv\Scripts\python.exe` como kernel y ejecuta todas las celdas en orden. La ejecución usa rutas relativas a la raíz del clon.

| Notebook | Recorrido y alcance |
|---|---|
| [Sprint 1](Sprint_01_Demostracion.ipynb) | Muestras verificables de las tres fuentes, normalización, duplicación, cuarentena y seis eventos de una ventana con once características. Los totales globales provienen de resultados previos. |
| [Sprint 2](Sprint_02_Isolation_Forest.ipynb) | Particiones originales, dos configuraciones, modelo oficial, métricas agregadas, cotejo de 281 predicciones y generación de 21 alertas. Activa `REENTRENAR` para ajustar ambos bosques en memoria sobre entrenamiento y verificar validación. |

Las comprobaciones funcionales y el ajuste con los datos publicados son reproducibles. El recálculo de métricas supervisadas exactas exige etiquetas sintéticas reservadas. Los notebooks usan el modelo congelado y los datos del clon sin conexión a Supabase.
