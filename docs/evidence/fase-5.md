# Evidencia de fase 5 · RF07 y seguridad integral

Corrida de aceptación UTC `2026-12-05T00:24:02.116Z`. Windows NT 10.0.26200 x64, 12 procesadores lógicos, PostgreSQL 17.12 nativo, Python 3.12.16, Node 24.22.1, npm 11.19.1, Playwright 1.65.2 y Chromium 159.0.8154.6. El entorno usó el frontend compilado con Vite 8.4.1 y Recharts 3.11.3, un clúster temporal y cuentas ficticias. El directorio carece de metadatos Git.

## Resultados de aceptación

| Prueba | Resultado esperado | Resultado observado | Estado |
|---|---|---|---|
| T14 · autorización y privacidad | Solo administración consulta y exporta. La descarga exige CSRF. Las celdas quedan inertes | Las rutas administrativas dieron 401 sin sesión y 403 al rol empleado. La exportación sin CSRF dio 403. Pasaron ocho casos de prefijos en CSV, las comprobaciones de política de origen y CORS, redacción, salida de texto y los límites. En Chromium se observaron 0 infracciones de CSP en el recorrido. PostgreSQL confirmó lectura de experimentos por la API y denegación de inserción de experimentos y borrado de eventos. El sondeo no cambió la última actividad. | PASS en laboratorio nativo |
| T15 · migración y disponibilidad | Conservar filas desde la fase 4, advertir la caída y recuperar registros al reiniciar | Se aplicó `0005_security_dashboard` sobre la revisión 0004 y quedaron disponibles los eventos previos. Con PostgreSQL detenido, `health` respondió 200, `ready` 503 y el dashboard mostró un error. Tras reiniciar, `ready` volvió a 200 y la consulta directa devolvió los cinco recuentos previos. | PASS |
| T16 · resumen e historial | Los filtros y la descarga reflejan los datos persistidos. La vista funciona en escritorio y móvil | Navegador, CSV y PostgreSQL coincidieron en 2 análisis, 1 de riesgo alto, 1 alerta, 2 bloqueos confirmados y 0 revocaciones en esta corrida. Con el filtro de runner, riesgo alto y prevención quedaron visibles los 2 bloqueos y 0 análisis. Se verificaron paginación, estados vacíos, detalle y auditoría. La vista móvil tuvo un ancho de documento de 390 px en un viewport de 390 px. | PASS |
| T16 · registro de experimentos | El operador registra corridas y el administrador consulta y descarga los casos | En un esquema temporal se cargaron 2 casos de aceptación etiquetados como fixture. Repetir el mismo manifiesto añadió 0 filas y se rechazó reutilizar el UUID con otro hash. Se probaron consulta paginada y descargas CSV/JSON. Chromium verificó el estado vacío de la vista en la base del recorrido. | PASS con fixture de aceptación del registro |
| T16 · evidencia de bloqueo | El conteo exige evidencia de navegador y servidor | Se importaron las 2 confirmaciones observadas en T07 y T09 en la fase 3. La segunda importación añadió 0. En la prueba negativa, un incremento del contador invalidó la confirmación. La instalación reportada se conservó como reporte. | PASS |
| RNF02 · retención | Contar y eliminar explícitamente solo eventos ordinarios vencidos | Se probó en una transacción que se revirtió dentro de un esquema temporal. El único evento ordinario elegible quedó fuera de la selección posterior. Auditoría y eventos con evidencia se conservaron. | PASS en transacción de prueba |

Las dos confirmaciones del dashboard provienen de la evidencia existente de la fase 3. Los valores ilustran la reconciliación de registros en este clúster. La evaluación E1–E3 corresponde a la fase 6.

## Ejecuciones

| Comando | Código y resultado |
|---|---|
| `python scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --dashboard-lab` | 0 · 99 pruebas backend en 48,78 s. Un caso Playwright de aceptación en 26,4 s (43,3 s de sesión de pruebas). Comprobación SQL posterior al reinicio aprobada. |
| Mismo verificador con `--iam-lab` | 0 · 99 pruebas backend en 49,10 s y 3 casos Chromium en 43,2 s. Pasaron la regresión de los analizadores de URL y mensajes, el recorrido A/B con CTAP2 virtual y la comprobación de persistencia de la passkey. |
| Mismo verificador con `--extension-lab` | 0 · 99 pruebas backend en 50,69 s y 1 caso Chromium de T06–T09 en 26,6 s (27,7 s de sesión). Se repitió la verificación de navegador y contador con la API detenida. PostgreSQL registró un análisis de host, dos instalaciones y una retirada como reportes del cliente. |
| `npm run lint`, `npm run build`, `ruff check --config backend/pyproject.toml backend scripts`, `python -m compileall -q backend/app backend/alembic scripts` | 0 · TypeScript, ESLint, Vite, Ruff y compilación Python aprobaron. |
| `npm ci --offline --cache ../.cache/npm --no-audit --no-fund --ignore-scripts` | 0 · 213 paquetes instalados usando el lockfile. La compilación posterior reprodujo los nombres hash de los artefactos. |
| `python -m alembic upgrade head --sql` desde `backend` | 0 · SQL generado. La revisión también se aplicó en PostgreSQL durante la prueba. |
| `docker-compose -f compose.yaml -f compose.lab.yaml -f compose.ml.yaml config --quiet` | 0 · Configuración estática validada. Se comprobó en configuración procesada que solo se publican puertos de loopback, la red de la API es interna, PostgreSQL carece de puerto publicado y no se configura modo privilegiado, red host o montaje del socket. |
| `npm audit --json` | 0 · 0 avisos reportados para 255 entradas de dependencias del árbol de npm. |
| `python -m pip_audit --disable-pip --no-deps --require-hashes --progress-spinner off -r <lockfile>` | 0 para cada archivo · 46 dependencias en backend de ejecución, 55 en pruebas y 57 en ML. El servicio no devolvió avisos conocidos para las versiones consultadas. |
| `uv pip check --python .venv/Scripts/python.exe` | 0 · 57 paquetes instalados compatibles. |
| `python -m pytest -q ml/tests` con `PYTHONPATH=backend`, `node --test extension/tests/protection.test.js`, `python -m pytest -q lab/neutral-site/test_server.py` | 0 en cada ejecución · 8 pruebas de ML, 5 de extensión y 2 del sitio neutro. |

La advertencia de importación de OpenTelemetry sigue presente. La evaluación comprobó el frontend con Vite Preview, replicando las cabeceras CSP configuradas para Nginx. La ejecución de Nginx y el despliegue con Docker Engine quedan pendientes.

## Archivos e integridad

| Archivo | SHA-256 |
|---|---|
| [Observación Chromium y consulta PostgreSQL](fase-5-dashboard/T14-T16_Chromium_PG_2026-12-05.json) | `9c88bb3d6e73150e7b70b56c9825165aa1c883cb4cc2edaedbb86c5ea6ef716c` |
| [Resumen en escritorio](fase-5-dashboard/T16_A_resumen_2026-12-05.png) | `7e7517b9675b394d63d19c4759b116bf73301462cede373a91673d65d329131b` |
| [Incidentes filtrados](fase-5-dashboard/T16_A_incidentes_2026-12-05.png) | `6b468a94809320f2e04600eec93c4e1107e6de35f16363c244bcc52cb9ce7dbf` |
| [Resumen móvil](fase-5-dashboard/T16_A_movil_2026-12-05.png) | `80a4d1ae594350d7dd57bde75bd08ec5b547c3b829c01498e3e4dd1794235ce0` |
| [Estado degradado del dashboard](fase-5-dashboard/T15_B_degradado_2026-12-05.png) | `4d16d02bcec8f3f3797b156a7bfe5c90c12ccb569ec13326e065ab355204c0ef` |
| [CSV descargado en Chromium](fase-5-dashboard/T16_metricas_2026-12-05.csv) | `ab826ffa1adb6ac4c66a0a56bd07fbb7ed5f557082038d0ff0e7ff95a31df52d` |
| `0005_security_dashboard.py` | `dffa0619bc7a25e5b2ec23a7f229e7c0faa09c49c03400322e5264a446f988b5` |
| `frontend/package-lock.json` | `12d4aea31d56ad4cd9ddd288a5886f9a5f3f67dc1a6b1398cab2d628019eb276` |
| `frontend/vite.config.ts` | `84389c673fb253ec462cb41c201259f0a92d262b106e8fca1df91f9c6a34ef80` |
| `compose.yaml` | `38eb454262479d83544e07ad3fc9224b5a7df1092e46981008760c504fbb18ea` |
