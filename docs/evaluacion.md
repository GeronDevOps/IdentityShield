# Ejecutar la evaluación

Usa una terminal desde la raíz y el entorno Python 3.12 con las dependencias bloqueadas. Para Chromium en Windows prepara el frontend con `npm ci` y `npm run build`, y la caché y los binarios portables descritos en el [manual técnico](manual-tecnico.md#verificación-nativa-opcional-en-windows).

## E1 · holdout por tarea

Para reproducir el ensayo funcional, usa las fixtures versionadas y los modelos locales de confianza entrenados como indica el [manual de ML](ml.md). Ajusta la ruta y los dos hashes a las tarjetas que aprobaste. La evaluación usa la semilla registrada y verifica la partición antes de puntuar.

```powershell
$env:PYTHONPATH = (Join-Path $PWD 'backend')
$models = 'ml/artifacts/phase2-verified'
$urlCard = (Get-Content "$models/url/model_card.sha256").Trim()
$messageCard = (Get-Content "$models/message/model_card.sha256").Trim()
& ./.venv/Scripts/python.exe -m ml.src.evaluate_holdout --task url --dataset ml/datasets/fixtures/url.csv --manifest ml/datasets/fixtures/url.json --model-root $models --card-sha256 $urlCard --output .cache/reproduccion-e1/url.json
& ./.venv/Scripts/python.exe -m ml.src.evaluate_holdout --task message --dataset ml/datasets/fixtures/message.csv --manifest ml/datasets/fixtures/message.json --model-root $models --card-sha256 $messageCard --output .cache/reproduccion-e1/message.json
```

Para E1 externo se requieren dos CSV independientes, uno de URLs y otro de mensajes, con sus manifiestos de autorización, licencia y revisión de privacidad. Entrena cada modelo sobre la parte de entrenamiento del corpus autorizado con el CLI existente y usa el mismo corpus y su tarjeta aprobada en `evaluate_holdout`. El comando reconstruye train, validación y test sin ajustar el estimador. Utiliza el [formato de datos](../ml/datasets/README.md) y la plantilla de encabezado en [CSV](../ml/datasets/authorized-template.csv). Las fixtures sirven para comprobar el funcionamiento del procedimiento.

## E2, E3 y latencia local

```powershell
& ./.venv/Scripts/python.exe scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --experimental-lab --e1-input .cache/reproduccion-e1/url.json --e1-input .cache/reproduccion-e1/message.json --experiment-output docs/evidence/reproduccion-t17
```

La opción `--e1-input` es repetible y acepta registros E1 de procedencia explícita. El verificador prepara un clúster y perfiles temporales, emite las fixtures en memoria, ejecuta las pruebas backend y los recorridos de Chromium, y comprueba que la cantidad de observaciones importadas coincide con PostgreSQL. Guarda el diagnóstico de ejecución en `.cache` y detiene sus procesos al finalizar. Los puertos de prueba son 55432, 8000, 8080 y 8081 en loopback.

## Regenerar e importar

El directorio final guarda las observaciones `raw-*.json`, los CSV redactados, `metrics.json`, `report.md` y los manifiestos que lee el dashboard. Usa un directorio nuevo para regenerarlo.

```powershell
$env:PYTHONPATH = (Join-Path $PWD 'backend')
& ./.venv/Scripts/python.exe -m app.experiments.report --input docs/evidence/reproduccion-t17/raw-E1-url-fixture.json --input docs/evidence/reproduccion-t17/raw-E1-message-fixture.json --input docs/evidence/reproduccion-t17/raw-E2-lab.json --input docs/evidence/reproduccion-t17/raw-E3-lab.json --latency docs/evidence/reproduccion-t17/raw-latency.json --output .cache/informe-t17
```

Si la corrida contiene `raw-api-resources.json`, añade `--api-samples` con esa ruta para reproducir el cálculo de CPU y RAM. El muestreador de Windows toma CPU acumulada y memoria residente del proceso API aproximadamente cada 150 ms. El informe usa las muestras que abarcan la ventana de análisis. La CPU se expresa en porcentaje de un núcleo y la RAM indica el máximo observado en las muestras.

Para registrar un informe nuevo en la instancia del laboratorio, ejecuta el mismo comando con `--output` dentro de `docs/evidence` y con `--evidence-root docs/evidence --register` desde el rol propietario local. El importador existente permite cargar manifiestos individuales por SHA-256. [Contrato del dashboard](dashboard.md#registro-de-experimentos).
