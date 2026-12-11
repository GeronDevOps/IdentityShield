# Evidencia de fase 7 · reproducción y entrega

[Protocolo de extracción y verificación](../entrega.md) · [Informe académico](../reports/informe-final.md) · [Guion](../reports/guion-sustentacion.md) · [Matriz de aceptación](../trazabilidad.md).

Las mediciones de eficacia y rendimiento que sustenta el informe proceden del [registro T17](fase-6.md). La regresión de entrega comprueba la instalación desde los lockfiles y el funcionamiento local de los componentes del ZIP.

## Extracción e instalación

Windows NT 10.0.26200 x64, Python 3.12.16, Node 24.22.1, npm 11.19.1, uv 0.13.13, PostgreSQL 17.12, Playwright 1.65.2 y Chromium del laboratorio. Para la copia limpia se reutilizaron las cachés de paquetes y los binarios de herramientas del equipo. El ZIP solo aportó las fuentes, fixtures y evidencias.

| Comando o prueba | Código y resultado |
|---|---|
| `python scripts/package_delivery.py build .cache/f7/candidato.zip` y extracción del candidato | 0. 226 archivos de contenido verificados antes de extraer. Se creó un entorno virtual nuevo dentro de la extracción. |
| `uv pip sync --offline --require-hashes --index-url https://pypi.org/simple --python <python-limpio> ml/requirements.lock` y `uv pip check` | 0 con la caché de lockfiles. 57 dependencias instaladas y compatibles. La primera caché consultada no tenía Alembic 1.20.1. |
| `npm ci --offline --cache <caché> --no-audit --no-fund`, `npm run lint` y `npm run build` dentro de la extracción | 0 en cada comando. npm instaló 213 paquetes. ESLint, TypeScript y Vite aprobaron. |
| `python scripts/init_lab.py` y `docker-compose -f compose.yaml -f compose.lab.yaml -f compose.ml.yaml config --quiet` dentro de la extracción | 0. Se generó la configuración local fuera del archivo distribuido. Compose 5.8.1 validó el conjunto de archivos. |
| `python -m pytest -q ml/tests lab/neutral-site/test_server.py scripts/test_package_delivery.py` y `node --test extension/tests/protection.test.js` | 0 en ambas. 14 pruebas Python y 5 pruebas de extensión. Incluyen reproducción binaria del ZIP de prueba, detección de contenido alterado, un marcador de clave ficticio y protección de la plantilla de entorno. |
| `python -m ml.src.train` y `python -m ml.src.evaluate_holdout` para URL y mensaje con semilla 1729 | 0 en ambas tareas. Se generaron tarjetas y modelos desde las fixtures y se obtuvieron 12 decisiones por tarea. [Comandos](../evaluacion.md). |

Las 24 decisiones E1 reprodujeron identificadores, grupos, clases observadas y etiquetas esperadas del registro publicado. Las tarjetas regeneradas llevan el identificador del nuevo artefacto.

## Cobertura informativa

Se instrumentaron los tres archivos de pruebas unitarias del motor URL, mensajes y credenciales públicas con el módulo estándar `trace` de Python 3.12. Se excluyeron los directorios del intérprete y del entorno virtual. Pasaron 62 pruebas en 25,88 s.

| Módulo | Líneas reconocidas por trace | Cobertura redondeada |
|---|---:|---:|
| `app.detection.heuristic` | 57 | 94 % |
| `app.detection.message_text` | 97 | 96 % |
| `app.detection.url_parser` | 97 | 100 % |
| `app.auth.passkeys` | 138 | 27 % |

El 27 % de passkeys corresponde a la selección unitaria, que ejercita la admisión de claves. Las ceremonias de integración y navegador se evaluaron en recorridos aparte. La medición informa líneas para esta selección y omite cobertura de ramas y del sistema completo.

## Regresión nativa

El verificador `scripts/verify_phase1_windows.py` se ejecutó desde la extracción, con los binarios de PostgreSQL y la caché de Chromium del equipo. El candidato incorporó las correcciones del runner y del test. Los ensayos se ejecutaron en serie con un clúster nuevo para cada recorrido.

| Recorrido | Código y resultado |
|---|---|
| `--dashboard-lab` | 0. 102 pruebas de backend en 50,13 s y un caso de Chromium en aproximadamente 1,5 min. La API mantuvo salud HTTP 200 durante la caída y disponibilidad HTTP 503. Tras el reinicio la disponibilidad volvió a 200. SQL, navegador y CSV coincidieron en 2 análisis, 1 de riesgo alto, 1 alerta, 2 bloqueos previamente confirmados y 0 revocaciones. |
| `--experimental-lab --e1-input .cache/f7-e1/url.json --e1-input .cache/f7-e1/message.json --experiment-output docs/evidence/f7-experimental` | 0. 102 pruebas de backend en 38,82 s y dos casos de Chromium en 48,2 s. E3 tardó 29,0 s y E2 tardó 11,8 s. El verificador reconcilió 79 observaciones con PostgreSQL. Este recorrido constituye una regresión separada del informe original. |
| `python -m app.experiments.report` desde la extracción, con los archivos redactados de la fase 6 | 0. El informe experimental, las métricas y cuatro CSV coincidieron byte por byte con la evidencia distribuida. |
| `ruff check --config backend/pyproject.toml backend scripts ml/src`, `python -m compileall -q backend/app backend/alembic scripts ml/src` y repetición de `npm run lint` | 0 en cada comando con las correcciones de cierre. |

[Registro de recuperación y permisos de PostgreSQL](fase-7-dashboard.json), SHA-256 `3100d3ca97a6b5743a6f1498d5ed44c2609cb4b107681bb7cd67d7a0be10b0c8`.

Para ambas corridas se indicaron `--postgres-bin` y `--browser-cache` con rutas a las herramientas locales. Se detuvieron los clústeres temporales. Los puertos 55432, 8000, 8080 y 8081 quedaron sin escucha. Se conserva la advertencia de importación de OpenTelemetry.

## Control del informe y del ZIP

Se cotejaron literalmente los cinco encabezados del informe con REQUIREMENTS y se comprobaron los siete tramos consecutivos del guion, que suman 560 segundos planificados. Se revisaron los enlaces internos y el inventario de evidencia. Los JSON distribuidos se revisaron para detectar campos de credenciales o paquetes WebAuthn.

El cierre comprueba el ZIP con `python scripts/package_delivery.py verify entrega/IdentityShield-entrega.zip` y una extracción separada. La comparación de archivos de código, configuración y fixtures con la copia de la regresión comprueba la identidad del contenido ejecutable. El SHA-256 del ZIP va en el archivo compañero de la entrega.

La aceptación integral conserva los pendientes de E1 externo, T18 en Chrome y Edge, Windows Hello o llave física, y Docker Engine/Nginx. [Estado por criterio](../trazabilidad.md) · [Procedimientos pendientes](../entrega.md#aceptación-pendiente).
