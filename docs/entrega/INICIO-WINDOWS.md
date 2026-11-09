# Instalación y ejecución local en Windows

Usa PowerShell, Git, Python **3.13.9**, Node.js **24.15.0** con npm y Edge o Chrome. El cargador verifica la versión exacta de Python y las dependencias científicas con que se generó el modelo. La instalación descarga paquetes de Python y npm. Después, la demostración funciona con los recursos del clon.

## Clonar e instalar

```powershell
git clone https://github.com/omparedes/sistema-deteccion.git
Set-Location sistema-deteccion
python --version
node --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements-demo.txt
npm.cmd --prefix apps/web ci
Get-FileHash demo/hu07/alternativa.joblib -Algorithm SHA256
```

La huella esperada es `26a6cac2bd3dcde74aa65c6bfad761b6255a53829e695445e3090231c98c2ad8`. En la misma carpeta deben estar `manifest.json`, `bundle.json` y `report.json`. Usa el modelo del repositorio y verifica su huella antes de cargar el joblib. Los recursos de la interfaz están en `apps/web/public`.

El clon completo incluye los datos históricos sintéticos del proyecto. Usa `requirements-demo.txt` para la aplicación y las dependencias adicionales de la [guía de pruebas](PRUEBAS-LOCALES.md) para desarrollo. El modo demostrativo usa los archivos locales de forma predeterminada y prescinde de configuración Supabase.

## Abrir dos terminales

Desde la raíz del clon, en la primera terminal, inicia FastAPI.

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.api.app.main:app --host 127.0.0.1 --port 8007 --no-access-log
```

En la segunda terminal, también desde la raíz, inicia Angular.

```powershell
npm.cmd --prefix apps/web start -- --host 127.0.0.1 --port 4207
```

Abre [el dashboard](http://127.0.0.1:4207). Mantén ambas terminales abiertas durante la demostración y detén los servicios con Ctrl+C. También puedes usar los scripts de inicio de `scripts/distribution`.

## Recorrer la demostración

1. **Monitoreo de anomalías.** Revisa 2.102 ventanas, 281 predicciones y 21 alertas. Prueba los filtros y el detalle.
2. **Laboratorio de detección.** Carga cada escenario y ejecuta el análisis. Espera 0,372284 para la actividad habitual, 0,717799 para la inusual y 0,846314 para alto volumen. Los dos últimos tienen prioridad alta.
3. **Trazabilidad de actividades.** Abre la alerta de EMP009 del 27 de septiembre, 20:00–21:00 Lima. Recorre sus doce eventos, características y alerta.
4. **Comparador.** Contrasta actividades históricas o simuladas y consulta perfiles sintéticos.
5. **Modelo y evaluación.** Revisa las dos configuraciones originales, sus parámetros y la matriz agregada.
6. **Evidencias y capacitación.** Consulta las capturas, la ficha imprimible, el glosario y los recorridos.

## Resolver fallos frecuentes

| Síntoma | Comprobación |
|---|---|
| Python no se encuentra | Abre una terminal nueva y comprueba `python --version`. Si hay varias instalaciones, crea el entorno con la ruta de Python 3.13.9. |
| Falta `.venv` o un paquete | Ejecuta `python -m venv .venv` y el comando de instalación desde la raíz. |
| Node incompatible o instalación npm incompleta | Comprueba `node --version` y repite `npm.cmd --prefix apps/web ci` con la versión indicada. |
| Puerto ocupado | Cierra el proceso propio anterior o elige otro puerto. Si cambias 8007, actualiza `apps/web/proxy.conf.json` y reinicia Angular. |
| FastAPI desconectado o error de proxy | Comprueba [la respuesta de salud](http://127.0.0.1:8007/health), la terminal de la API y el destino de `/api/**`. |
| Modelo ausente o incompatible | Comprueba la huella, los cuatro recursos de `demo/hu07` y las versiones. Reinicia la API tras corregirlos. |
| Error al cargar el snapshot | Comprueba `apps/web/public/dashboard-snapshot.json` y reinicia Angular desde el clon correcto. |
| PowerShell bloquea scripts | Usa los comandos directos con `npm.cmd` y `.venv\Scripts\python.exe`. Trabaja en una carpeta de usuario con permisos de escritura. |

Los [notebooks](../../demo/notebook/README.md) y las [pruebas locales](PRUEBAS-LOCALES.md) tienen instrucciones propias.
