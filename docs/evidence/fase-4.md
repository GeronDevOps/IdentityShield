# Evidencia de fase 4 · RF05 y RF06

Corrida de navegador UTC `2026-12-04T20:30:48Z`. Windows x64, Python 3.12.16, Node 24.22.1, PostgreSQL 17.12, python-fido2 2.2.1, cryptography 51.0.1, Playwright 1.65.2 y Chromium 159.0.8154.6. Clúster temporal, cuentas ficticias nuevas y autenticador virtual CTAP2. El portal y la página neutra usaron exclusivamente loopback. Git no estaba inicializado en el directorio.

## Resultados por criterio

| ID | Escenario | Resultado observado | Estado |
|---|---|---|---|
| T10 | Presentar el mismo valor ficticio preconocido a las cuentas A y B | A respondió HTTP 200 y abrió el perfil. B respondió HTTP 401. PostgreSQL confirmó que la cuenta B carecía de hash de contraseña. | PASS |
| T11 | Enrolar B mediante código temporal y autenticar con una passkey | El registro del navegador respondió 204 y el acceso 200. El perfil se mostró como passkey-only. PostgreSQL confirmó el código consumido, la credencial registrada y el avance del contador. | PASS con Chromium y CTAP2 virtual |
| T12 | Reto de otra ceremonia, firma inválida, paquete con origen diferente, credencial de otra cuenta, reuso, vencimiento y operación incorrecta | El servidor respondió 401 por cada prueba negativa. De dos verificaciones concurrentes de un mismo reto, una devolvió 200 y la otra 401. Código consumido y estado de los retos usados vacío en la consulta final. | PASS en el laboratorio |
| T12 · navegador | Solicitar el RP `localhost` desde la página neutra `127.0.0.1:8081` | Chromium devolvió `SecurityError` antes de entregar una aserción. El caso de origen en `clientDataJSON` de la fila anterior se probó por separado contra el servidor. | PASS en Chromium |
| T13 | Rotación de cookie, revocación propia y administrativa, expiración absoluta y por inactividad | Los accesos con sesiones revocadas o vencidas devolvieron 401. La sesión propia no revocada y la sesión administrativa siguieron funcionando. La revocación de B desde el portal impidió volver a consultar el contenido protegido. | PASS |
| T14 | Roles, CSRF, origen, tasa y almacenamiento mínimo | Un empleado no pudo abrir la sesión administrativa ni revocar la de otro usuario. La revocación sin CSRF o desde otro origen respondió 403. El noveno intento de contraseña devolvió 429. La prueba de clave COSE rechazó campos ajenos al conjunto público ES256. | PASS en alcance de fase 4 |

La comprobación física con Windows Hello o llave compatible queda pendiente. El ensayo A/B de aceptación usó una sola pareja de cuentas. El protocolo y la medición de E3 corresponden a la fase 6.

## Reproducción y resultados de ejecución

| Comando | Evidencia |
|---|---|
| `python scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --iam-lab` | Código 0. 87 pruebas backend aprobadas en 49,65 s, incluidas las de PostgreSQL. Playwright aprobó 3 casos en 53,2 s. El recorrido IAM duró 16,9 s. La consulta final verificó persistencia, código consumido, contador avanzado y limpieza de retos consumidos. |
| `ruff check --config backend/pyproject.toml backend scripts`, `python -m compileall -q backend/app backend/alembic scripts`, `npm run lint` y `npm run build` | Código 0. |
| `python -m alembic upgrade head --sql`, desde `backend` | Código 0. Se generó la revisión `0004_portal_webauthn`. La misma revisión se aplicó al clúster de prueba. |
| `docker-compose config --quiet` | Código 0 en validación estática. La ejecución con Docker Engine queda pendiente. |

La advertencia de importación de OpenTelemetry sigue presente. Los registros de prueba contienen resultados y una captura del perfil ficticio. Se excluyeron los cuerpos de credenciales de los artefactos de evidencia.

## Archivos e integridad

- SHA-256 `41a68cfd0f899855567da469ffa32be1fbb032613196e0cdf54506808993e9ba`. [Resultados por caso de Chromium](fase-4-iam/T10-T14_Chromium_2026-12-04.json).
- SHA-256 `4c0f6b33c781b3a705a472f02c9d395532b59d54d80a3fdc35d636cc74718635`. [Cuenta B autenticada por passkey virtual](fase-4-iam/T11_B_2026-12-04.png).
- SHA-256 de la migración `8c85463fb8cd475ac3d3000d4290acefcad2dc7b429fa29f037569165fe8b331`.
- SHA-256 de `backend/requirements.lock` `4c8147fe0a2151fe4ce03ceba8d079a9833430ad4b89d880e2a3bbf7bb52a5bb`.
- SHA-256 de `backend/requirements-test.lock` `d5632eb4827efedca829ae6908c53fd0d644dc5516c344ed5780d59c337f13ab`.
- SHA-256 de `ml/requirements.lock` `dffe00dd46c0dcafe7b8173099b4791b743348f3c2c66dca02f84da69acd5f0c`.
