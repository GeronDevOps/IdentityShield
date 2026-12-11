# Evidencia de fase 3 · RF04

Corrida UTC `2026-12-04T20:08:03Z`, Windows NT 10.0.26200 x64, Node 24.22.1, Python 3.12.16, PostgreSQL 17.12, Playwright 1.65.2 y Chromium incluido 159.0.8154.6. Se usaron un clúster nuevo, un perfil Chromium aislado, un token temporal de prueba y el sitio neutro con contadores en cero. Git devolvió 128 porque el directorio carece de metadatos de repositorio.

| ID | Navegación o condición | Navegador y servidor | Estado |
|---|---|---|---|
| T06 | Analizar host en observación y abrir `/riesgo` | El popup mostró `host-only` con cero reglas instaladas. PostgreSQL registró un análisis de host. El navegador recibió HTTP 200 del sitio neutro y el contador de riesgo pasó de 0 a 1. | PASS en Chromium |
| T07 | Abrir `/riesgo` con una regla verificada | Chromium mostró la advertencia. El contador de riesgo quedó en 1 y el contador del caso quedó en 0. La URL de la advertencia carecía del fragmento y los parámetros de la prueba. | PASS en Chromium, redirección previa confirmada |
| T08 | Abrir `/legitimo`, `/riesgo-info`, el portal y `/api/v1/health` en prevención. Retirar la regla y volver a abrir `/riesgo` | Los cuatro controles devolvieron HTTP 200. Cada ruta neutra de control sumó una solicitud. Con cero reglas, el contador de riesgo pasó de 1 a 2. | PASS en Chromium |
| T09 | Detener Uvicorn con la regla instalada. Sincronizar, intentar analizar y abrir `/riesgo`. Retirar la regla con la API todavía caída | El popup mostró **Degradada**, una regla verificada y el error al intentar analizar. La página de advertencia apareció y el contador de riesgo quedó en 2 con cero solicitudes del caso. Tras la retirada, el contador pasó de 2 a 3. | PASS en Chromium, redirección previa confirmada durante la caída |
| T18 | Instalación manual en Chrome 158.0.8127.108 y Edge 157.0.4341.60 | Se identificaron ambos ejecutables. La habilidad `computer-use` exige confirmación específica para instalar extensiones por la interfaz y restringe cambios de seguridad de la aplicación. La corrida automatizada usó el Chromium incluido en Playwright. | Pendiente local en ambos navegadores |

PostgreSQL conservó un evento `analysis` con resultado `host_analyzed`, dos `policy_installed` y uno `policy_removed`, estos últimos con resultado `client_reported`. Las dos navegaciones confirmadas figuran en el archivo del runner. La retirada durante la caída fue comprobada desde el navegador y el servidor neutro.

## Comandos y resultados

| Comando | Salida real |
|---|---|
| `npm --prefix extension test` | Código 0, cinco pruebas sobre permisos, ámbito, redacción, opt-in y manejo de reglas en degradación. |
| `python -m pytest -q lab/neutral-site/test_server.py` | Código 0, dos pruebas de identificadores, contadores acotados y páginas sin campos de credenciales. |
| `python scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --extension-lab` | Código 0. 80 pruebas de backend aprobadas en 34,95 s con PostgreSQL nativo. Un recorrido Playwright aprobado en 8,7 s de ejecución total, con detención real y controlada de Uvicorn. |
| `ruff check --config backend/pyproject.toml backend lab scripts`, `npm run lint` y `npm run build` | Código 0 en las repruebas. |
| `python -m alembic upgrade head --sql` y `docker-compose -f compose.yaml -f compose.lab.yaml config --quiet` | Código 0. La inspección de Compose confirmó publicaciones de 8080 y 8081 en `127.0.0.1` y la red privada interna. Docker Engine no estaba disponible para ejecutar el despliegue. |

La fase verificó casos de aceptación controlados. La evaluación experimental E2 tiene su propio protocolo y tamaño de muestra en la fase 6.

## Archivos de la corrida

- SHA-256 `7acaaf71b1e0a44bb5c1501e657b9b942405ad787de5e256731bc8b813e9483b`. [Navegador, contador, códigos y duraciones por caso](fase-3-mv3/T06-T09_Chromium_2026-12-04.json).
- SHA-256 `b56bc931c4dffc4e95c5e0c6b0c6d5b32ced563c81bf0c69d27ca564ab96ff5b`. [Captura de la advertencia, T07](fase-3-mv3/T07_B_2026-12-04.png).
- SHA-256 `52dfd54318c2fc1ae3f508d7ebc65eeb562cb19720f0961d039cb49427a10c21`. [Captura del estado degradado, T09](fase-3-mv3/T09_B_2026-12-04.png).
- SHA-256 del manifiesto `c493f12a9375121f674e645e89b37fea752328254125489262b1b3a33da3df55` y de `extension/rules/lab.js` `9cbe8dc72b70a624bab4018e3bf6777f5bd68c9e3283704eb047a44e8f1f23a5`.
- SHA-256 de `compose.lab.yaml` `3db1d8ff87aa22e42578a59ef6feaa7fc4763c1b4ce9741ac2c52804464283c5` y de la migración `d9fc2cc2c61ab27e1aaa23e14950e89f0afdb65b9598dff889f35f10c3f76e55`.
