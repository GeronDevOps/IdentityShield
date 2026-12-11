# Evidencia de las fases 0 y 1

Fecha UTC: 2026-12-04. Equipo Windows NT 10.0.26200 x64, 12 procesadores lógicos, aproximadamente 15,63 GiB de RAM total y 1,67 GiB libres en una consulta de seguimiento. PowerShell 7.6.9. Sin commit verificable en este directorio. Se usaron los hashes de configuración siguientes.

| Artefacto | SHA-256 |
|---|---|
| `compose.yaml` | `38eb454262479d83544e07ad3fc9224b5a7df1092e46981008760c504fbb18ea` |
| `backend/requirements.lock` | `8c05f0d9989963fbb663910d19a1471881e5cf63e24fe15a7c891a5e429cf278` |
| `backend/requirements-test.lock` | `099365492a7ffff515cb13494dce2db89f6eabb599294992afbd763512825f77` |
| `frontend/package-lock.json` | `571150f7de897d33dcf3e9a5bb656b2e5e917b01a68552e763399161600357b4` |
| Binarios de PostgreSQL 17.12 EDB, Windows x64 | `6ae2465747d38647b156ad2465b16a3e463e88e4b22bd8e154333144c7b04ef4` |
| `T15_URL_2026-12-04.png` | `ec37dfa96850c5835060d630c99f7b1256c75b30dde61196889d9f651c6663e3` |

## Comandos y resultados

| Prueba y precondición | Comando | Resultado y salida |
|---|---|---|
| F0. Generador de configuración local, con workspace sin `.env` | `python scripts/init_lab.py` dos veces | `0`, creó parámetros locales y conservó la configuración en la repetición |
| F0. Configuración Compose con CLI v5.8.1 | `docker-compose --profile test config --quiet` y comprobación del modelo `config --format json` | `0`, red privada interna. Única publicación web `127.0.0.1:8080`. API, BD, migración y pruebas sin puertos de host en Compose |
| RNF06. Instalación frontend con caché npm preparada | `npm ci --offline --no-audit --no-fund`, `npm run lint`, `npm run build` | `0`, `0`, `0`. Node 24.22.1, npm 11.19.1, React 19.3.1, Vite 8.4.1, Tailwind 4.3.5, TypeScript 5.9.3 y ESLint 10.16.0 |
| RNF06. Código Python y SQL inicial | `ruff check --config backend/pyproject.toml backend scripts`, `python -m compileall -q backend/app backend/alembic scripts`, `python -m alembic upgrade head --sql` desde `backend` | `0`, `0`, `0`. DDL, inserción de política y revisión Alembic visibles en el SQL |
| T01/T02/T14/T15. PostgreSQL real, clúster recién creado en loopback | `python scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers` | `0`. Regresión final: Pytest 66 aprobadas en 7,00 s, Playwright 1 aprobada en 42,8 s de ejecución total. Python 3.12.16, FastAPI 0.165.1, SQLAlchemy 2.0.58, Alembic 1.20.1, psycopg 3.3.9, PostgreSQL 17.12, Pytest 9.2.0, Playwright 1.65.2 y Chromium headless 159.0.8154.6 |
| RNF01. Reproducción Compose en contenedores Linux | `docker compose up -d --build`, `docker compose ps -a` | Pendiente local. Motor Docker no disponible. |

## Resultados por criterio

| ID | Escenario y resultado observado | Estado y limitación |
|---|---|---|
| T01 · RF01 | Entradas válidas, inválidas, Unicode, URL de 2048 caracteres y variantes de IP. Motor en frío con guardas para `getaddrinfo`, `connect`, `create_connection` y `requests.Session.request`: cero llamadas. | PASS. Son fixtures controladas. |
| T02 · RF01 | Caso de similitud con marca ficticia, señales y umbrales comprobados en Pytest. Chromium mostró las razones y la recomendación calculadas en el servidor. | PASS. El puntaje es una estimación de política. |
| T14 · RNF02/RNF03 | Argon2id, rol, expiración, revocación, origen exacto, CSRF, cuerpo acotado y rate limit validados. La URL rechazada no se reflejó, y el resultado válido quedó como texto sin credenciales, query, fragmento ni ruta. Chromium no solicitó orígenes ajenos al laboratorio. | PASS para fase 1. La extensión y WebAuthn tienen pruebas separadas en sus fases. |
| T15 · RF01/RNF04 | Alembic migró y volvió a ejecutar `upgrade head`. Un fallo forzado al guardar el evento revirtió también el análisis. En navegador, el registro siguió visible tras recargar. Con PostgreSQL detenido, `/ready` respondió `503` y `/health` respondió `200`. Después de reiniciar PostgreSQL, `/ready` respondió `200` y quedaron un análisis y un evento. | PASS con PostgreSQL nativo, incluyendo reinicio. Los montajes, Nginx y el arranque de contenedores están pendientes. |

[Captura del resultado real en Chromium](T15_URL_2026-12-04.png). El resultado del navegador corresponde a un caso ficticio. La captura se generó después de confirmar el POST y verificar el registro en el historial.
