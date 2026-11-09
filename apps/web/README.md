# Observatorio de anomalías

Aplicación Angular de demostración con datos sintéticos V2. Desde un clon completo, sigue la [instalación en Windows](../../docs/entrega/INICIO-WINDOWS.md).

La aplicación lee `public/dashboard-snapshot.json` para el monitoreo. El proxy local dirige `/api/**` a FastAPI en el puerto 8007. La API verifica el modelo y los recursos de `demo/hu07` antes de servir el historial y realizar inferencias.

El menú permite recorrer monitoreo, laboratorio, trazabilidad, comparación, evaluación y capacitación. Las simulaciones se mantienen en memoria. Las capturas y la ficha de ejemplo están en `public/evidence`.

Desde `apps/web`, usa `npm.cmd ci` para instalar, `npm.cmd run build` para compilar y `npm.cmd run test:browser` para verificar las vistas con ambos servidores iniciados. Edge es el navegador predeterminado de la suite. Consulta la [guía de pruebas](../../docs/entrega/PRUEBAS-LOCALES.md).
