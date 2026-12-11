# Evidencia de fase 6 · T17

La evaluación usa Windows NT 10.0.26200 x64, Python 3.12.16, Node 24.22.1, Playwright 1.65.2, Chromium 159.0.8154.6 y PostgreSQL 17.12 nativo. El directorio no tiene metadatos Git. [Protocolo congelado](../protocolo-experimental.md) · [Instrucciones de reproducción](../evaluacion.md).

## Resultados de T17

| Componente | Observaciones y estado |
|---|---|
| E1 · URLs | El holdout sintético tuvo 4 muestras, con 2 phishing y 2 legítimas. Cada una recibió 3 decisiones. Las tres variantes produjeron 2 VP y 2 VN, sin abstenciones. |
| E1 · Mensajes | El holdout sintético tuvo 4 muestras, con 2 phishing y 2 legítimas. Heurística e híbrido produjeron 2 FN y 2 VN. El modelo fixture solo produjo 2 VP y 2 VN. En producción, esa procedencia conserva la decisión heurística. |
| E1 · evaluación externa | Pendiente para ambas tareas. Se requieren CSV autorizados con procedencia, licencia, etiquetas por clase, grupos y revisión de datos personales. Los resultados de fixture solo verifican el procedimiento. |
| E2 · navegación | 40 intentos en un solo Chromium y dos rutas repetidas. En observación hubo 0/10 bloqueos de riesgo. En prevención hubo 10/10 confirmados por página de advertencia y ausencia de solicitud. La ruta legítima llegó al servidor en los 10 intentos de cada modo. |
| E3 · cuentas ficticias | La contraseña conocida abrió A en 3/3 intentos y B en 0/3. B accedió por passkey en 3/3. Chromium impidió solicitar una aserción desde el origen neutro en 3/3. El recurso protegido devolvió 401 en 3/3 controles tras revocación administrativa. |
| PostgreSQL | Se incorporaron 79 observaciones y 13 manifiestos al catálogo del dashboard en un clúster temporal. Una consulta independiente agrupó 24 filas E1 fixture, 40 E2 y 15 E3. |
| RNF05 · latencia | Cinco calentamientos y cien solicitudes exitosas. El p50/p95 del cliente fue 22,036/28,258 ms y el del motor, 2,489/3,414 ms. En E2, el p50/p95 de B menos A fue 6,446/28,609 ms para riesgo y 6,705/27,911 ms para la ruta legítima. |
| RNF05 · recursos | El PID muestreado coincidió con el trabajador Uvicorn del registro de arranque. En 17 muestras sobre 2,676 s, el proceso consumió 1,4375 s de CPU, equivalentes al 53,718 % de un núcleo en promedio, y alcanzó 232,59 MiB de memoria residente máxima observada. |

E2 reutiliza dos rutas de prueba y E3 reutiliza una pareja ficticia. Los resultados estiman el comportamiento de esos controles bajo el protocolo local. El riesgo de destinos nuevos, compromiso de sesión o dispositivo y recuperación insegura sigue presente.

## Ejecuciones

| Comando o verificación | Resultado |
|---|---|
| `python -m ml.src.evaluate_holdout` para ambas tareas con los parámetros del [manual](../evaluacion.md) y las tarjetas aprobadas | 0 en ambas. Registraron 12 decisiones por tarea el 2026-12-05 a las 00:40 UTC. |
| `python scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --experimental-lab --e1-input .cache/phase6-e1/url.json --e1-input .cache/phase6-e1/message.json --experiment-output docs/evidence/fase-6-ensayo` | 0. 102 pruebas de backend en 54,55 s. Dos casos de Chromium en 50,6 s de ejecución, 30,9 s para E3 y 11,8 s para E2. La ventana E2/E3 terminó alrededor de las 00:55:47 UTC. |
| `python -m app.experiments.report` desde los cuatro JSON, latencia y recursos publicados | Informe, métricas y cuatro CSV con SHA-256 reproducible desde los registros redactados. |
| `python -m pytest -q ml/tests` con `PYTHONPATH=backend`, `node --test extension/tests/protection.test.js`, `python -m pytest -q lab/neutral-site/test_server.py` | 0 en cada comando. 8, 5 y 2 pruebas aprobadas respectivamente. |
| `npm run lint`, `npm run build`, `ruff check --config backend/pyproject.toml backend scripts ml/src` y `python -m compileall -q backend/app backend/alembic scripts ml/src` | 0 en cada comando. Se mantiene la advertencia de importación de OpenTelemetry en Pytest. |
| `docker-compose -f compose.yaml -f compose.lab.yaml -f compose.ml.yaml config --quiet` | 0 para configuración. El despliegue con Docker Engine sigue pendiente. |

## Matriz de aceptación acumulada

| Requisito | Alcance verificado | Pendiente |
|---|---|---|
| RF01 / AC01 | Señales, redacción y persistencia con T01/T02/T15. [Fases 0–1](fases-0-1.md) | Evaluación externa de E1 URL. |
| RF02 / AC02 | Separación por grupos, inferencia y abstención con T03/T04 y comparación E1 fixture. [Fase 2](fase-2.md) | Corpus autorizados de URL y mensaje. |
| RF03 / AC03 | Análisis local del mensaje, URLs embebidas y redacción. [T05](fase-2.md) | Evaluación externa de E1 mensaje. |
| RF04 / AC04 | T06–T09 y E2 con Chromium y contador del servidor neutro. [Fase 3](fase-3.md) | Instalación y recorrido manual T18 en Chrome y Edge comerciales. |
| RF05 / AC05 | Acceso A/B, roles y revocación propia y administrativa. [Fase 4](fase-4.md) | El alcance observado corresponde al laboratorio. |
| RF06 / AC06 | Ceremonias WebAuthn y validación de origen con autenticador virtual. [Fase 4](fase-4.md) | Autenticador físico o Windows Hello. |
| RF07 / AC07 | Dashboard, exportaciones y persistencia, con registro de resultados T17 en PostgreSQL temporal. [Fase 5](fase-5.md) | Reproducción del despliegue con Docker Engine y Nginx. |
| RF08 / AC08 | Runner, cálculo sin denominador, comparaciones locales, CSV/JSON y registro PostgreSQL. E1 con fixtures y E2/E3 probados. | E1 externo. |

## Archivos de la corrida

- [Informe generado](fase-6-ensayo/report.md) · [métricas y hashes de configuración](fase-6-ensayo/metrics.json).
- [E1 URL](fase-6-ensayo/raw-E1-url-fixture.json) · [E1 mensaje](fase-6-ensayo/raw-E1-message-fixture.json) · [E2](fase-6-ensayo/raw-E2-lab.json) · [E3](fase-6-ensayo/raw-E3-lab.json).
- [CSV de URL](fase-6-ensayo/E1-url-fixture.csv) · [CSV de mensaje](fase-6-ensayo/E1-message-fixture.csv) · [CSV de navegación](fase-6-ensayo/E2-lab.csv) · [CSV de identidad](fase-6-ensayo/E3-lab.csv).
- [Muestras de latencia](fase-6-ensayo/raw-latency.json) · [muestras del proceso API](fase-6-ensayo/raw-api-resources.json) · [manifiestos del dashboard](fase-6-ensayo/manifests).
- [E2 observación](fase-6-ensayo/T17_A_E2_2026-12-05.png) · [E2 advertencia](fase-6-ensayo/T17_B_E2_2026-12-05.png) · [E3 B autenticada](fase-6-ensayo/T17_B_E3_passkey_2026-12-05.png) · [E3 revocación](fase-6-ensayo/T17_B_E3_revocada_2026-12-05.png).

SHA-256 del manifiesto local `lab/scenarios/phase6.json` `b85817ea73fba01595928827a06c349f2a7b87d538d6372b2cb066d1949d0edb`. SHA-256 de la política E1 `59787bd2e6fc9f43e018881d743db07a4896aa42cdeb3ca952876cd97e377846`. La semilla registrada en las tarjetas de E1 es 1729.

| Artefacto | SHA-256 |
|---|---|
| `metrics.json` | `28b567145bcd398359d56d68b39d70eae8750fc0de2a1c7597a27214d744696f` |
| `report.md` | `3367c6b65a92f02ebb374bd2aeaf4a8ad2aff95e4aa5fc68436d825610971e65` |
| `raw-E1-url-fixture.json` | `00d6ee0ea0f41a1b66f39c69f5b25e1f33c1cdc9e48d0fa4de952e2092c17b34` |
| `raw-E1-message-fixture.json` | `712921a45c2294431bb58b605b549579928c9c55af2d6fec8f86a4b1e788c7e2` |
| `raw-E2-lab.json` | `ac141612364d1c0584decb31770f86605c60a52f0f3346431df42282a0fdde7d` |
| `raw-E3-lab.json` | `7460d928c91f4fe78d9dd9c384d20f2b089172f292114cd645d35a65d2c433a6` |
| `raw-latency.json` | `5e7e1f35645c1c3063f72a37292f3f7d1488dc7da133ff3121c833f806de46dc` |
| `raw-api-resources.json` | `541ea1c5be644c1e668492cf34a3525000bd47ca88a96167ac200be68fe4b2fc` |
