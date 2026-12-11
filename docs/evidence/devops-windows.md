# Puesta en marcha nativa de Windows

Fecha UTC 2026-12-05. Windows NT 10.0.26200, Python 3.12.16, Node 24.22.1, npm 11.19.1, PostgreSQL portátil 17.12, Chromium de Playwright 159.0.8154.6 y Compose CLI 5.8.1. La carpeta carece de metadatos Git. El inventario inspeccionó las fuentes y evidencias mediante la lista de distribución. `.env`, estados personales y credenciales quedaron fuera de la lectura.

## Topología y configuración

| Comprobación | Resultado observado |
|---|---|
| CLI, servicio y named pipe de Docker Engine | Ausentes. CLI Compose portátil disponible. |
| `docker-compose.exe --env-file .env.example -f compose.yaml -f compose.lab.yaml -f compose.ml.yaml config --quiet` | Salida 0 con valores ficticios de validación. |
| Config resuelta de Compose | Web ligado a `127.0.0.1:8080` y sitio neutro a `127.0.0.1:8081`. API y PostgreSQL carecen de puertos publicados. La red `private` es interna. |
| `uv --cache-dir .cache/uv-cache pip check --python ./.venv/Scripts/python.exe` | Salida 0, 57 paquetes compatibles. El entorno virtual existente usa uv y carece del módulo pip. |
| `npm.cmd --prefix frontend ls --depth=0` | Salida 0. Dependencias directas del frontend resueltas. |
| Binarios de navegador comerciales | Chrome 158.0.8127.108 y Edge 158.0.4370.45 disponibles para validación manual. |

El clúster persistente se aprovisiona bajo `.cache/windows-lab`. Las aplicaciones quedan vinculadas a loopback y el inicio nativo conserva la configuración previa de Compose y los volúmenes existentes. Los secretos ficticios persistentes se cifran con DPAPI. Se registraron cuentas por nombre y modo de autenticación, sin guardar sus contraseñas, códigos ni tokens como evidencia.

## Entrenamiento

Se ejecutó `python -m ml.src.train` para URL y mensaje con sus CSV y manifiestos en `ml/datasets/fixtures`, `ml/configs/train.json` y semilla 1729. El arranque completó ambos entrenamientos y conservó los artefactos locales.

| Tarea | Versión | SHA-256 de la tarjeta |
|---|---|---|
| URL | `url-a0f6f340ddfa8a75` | `66e89dcc92f6f9bf905b0642a295b60bd4619807f7eb29d2c735842d28cdd820` |
| Mensaje | `message-70d1c9cd19bd37af` | `daa5bfb90e69bf7e4620f2f2f34db4c319f22be56c842232ea533bfe6e989823` |

Los modelos son de fixture. Los resultados E1 externos siguen como N/D porque no se encontró un corpus autorizado con licencia y manifiesto.

## Comprobación de los servicios persistentes

```powershell
& ./scripts/Start-IdentityShield.ps1
& ./.venv/Scripts/python.exe scripts/windows_lab.py import-report devops-windows-e2e
& ./.venv/Scripts/python.exe scripts/check_windows_lab.py
```

El inicio, los comandos de importación y la comprobación completa salieron con código 0. Se incorporaron 79 observaciones y una segunda importación incorporó cero. El frontend devolvió HTTP 200 al consultar la disponibilidad a través de su proxy. La API, el sitio neutro, el panel, OpenAPI y la política de la extensión devolvieron HTTP 200. URL y mensaje devolvieron HTTP 201 con inferencia de fixture evaluada. A entró al portal, B recibió HTTP 401 por contraseña y la consulta al espacio protegido tras el cierre de sesión recibió HTTP 401. La credencial temporal de la extensión permitió analizar el host y, tras revocarla, la consulta devolvió HTTP 401.

El rol limitado consultó Alembic `0005_security_dashboard`, dos análisis con modelo de URL y dos de mensaje (prueba inicial y repetición), y 79 observaciones en PostgreSQL. B aún carecía de passkeys en esta base persistente. `Get-NetTCPConnection -State Listen` devolvió una dirección de escucha `127.0.0.1` por puerto en 8000, 8080, 8081 y 55433. `Stop-IdentityShield.ps1` salió con código 0 y la consulta devolvió cero sockets en esos puertos. [Resultados HTTP y SQL](devops-windows-live.json) · [direcciones](devops-windows-listeners.json).

`windows_lab.py access` en un proceso no interactivo devolvió código 1 con una indicación para usar la terminal local.

Tras la detención y los recorridos automatizados, el arranque salió con código 0. Repetir el arranque conservó los cuatro procesos. La comprobación en modo de solo lectura confirmó HTTP 200, la misma revisión de Alembic, los cuatro análisis con modelo y las 79 observaciones previas. El laboratorio quedó activo con cuatro sockets IPv4 de loopback. [Evidencia después del reinicio](devops-windows-restart.json).

## Regresión automatizada

```powershell
& ./.venv/Scripts/python.exe scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --experimental-lab --e1-input .cache/phase6-e1/url.json --e1-input .cache/phase6-e1/message.json --experiment-output docs/evidence/devops-windows-e2e
```

Primera ejecución, salida 1 con 100 pruebas aprobadas y dos errores de conexión en la preparación de esquemas PostgreSQL. Tras ampliar de 3 a 10 segundos el plazo de conexión en los fixtures de integración, la repetición salió con código 0. Obtuvo 102 pruebas aprobadas y una advertencia de deprecación de la dependencia de telemetría de FastAPI. Chromium completó E3 en 28,7 s y E2 en 50,2 s. La base temporal confirmó 24 decisiones E1 reutilizadas, 40 observaciones E2 nuevas y 15 E3 nuevas. [Informe](devops-windows-e2e/report.md) · [captura de passkey virtual](devops-windows-e2e/T17_E3_B_passkey.png) · [captura de advertencia](devops-windows-e2e/T17_E2_B.png).

- E2 confirmó 10/10 bloqueos de riesgo en prevención, con advertencia visible y cero solicitudes al destino para cada caso. Las 10 navegaciones legítimas en prevención llegaron al sitio neutro.
- E3 registró contraseña ficticia concedida 3/3 veces en A y 0/3 en B. B obtuvo 3/3 accesos con su passkey virtual y los 3/3 rechazos de origen y acceso tras revocar.
- `pytest -q ml/tests scripts/test_package_delivery.py` salió con código 0, 12 pruebas aprobadas. `pytest -q lab/neutral-site` salió con código 0, dos pruebas aprobadas.
- `node --test extension/tests/protection.test.js` salió con código 0, cinco pruebas aprobadas.
- Ruff, ESLint, TypeScript y `npm run build` salieron con código 0.
- El verificador con `--skip-backend-suite --dashboard-lab` salió con código 0. Durante la caída real de PostgreSQL, `health` devolvió 200 y `ready` devolvió 503. Tras reiniciar la base, `ready` devolvió 200 y el panel, el CSV y PostgreSQL coincidieron. [Verificación de T14–T16](devops-windows-dashboard.json).
- El verificador con `--skip-backend-suite --iam-lab --ml-smoke-root` y los artefactos operativos salió con código 0. Pasaron tres pruebas de navegador sobre URL, mensajes e IAM. PostgreSQL confirmó la credencial de B, el contador, el consumo del código y la limpieza de retos. [Verificación WebAuthn](devops-windows-iam.json).
- El verificador con `--skip-backend-suite --extension-lab` salió con código 0. La prueba T06–T09 confirmó la advertencia y cero solicitudes a la ruta de riesgo con prevención, incluida la caída real de API. PostgreSQL conservó un análisis de host, dos instalaciones notificadas y una retirada notificada. En total pasaron siete casos de Chromium entre los cuatro recorridos. [Verificación MV3](devops-windows-extension.json).

## Incidencias operativas

- El primer arranque nativo quedó esperando tras iniciar PostgreSQL. El servidor estaba listo, pero `pg_ctl.exe` ya había salido y su descendiente conservaba un canal de salida capturado por Python. Se usó salida directa a disco para PostgreSQL y se evitó capturar tuberías en las operaciones cuyos resultados no se consumen. Se recuperó el clúster propio con una detención rápida de PostgreSQL y se conservó su directorio.
- El primer chequeo HTTP del cliente MV3 recibió 403 al enviar el origen web. La API exige el origen de la extensión para esa ruta. Se ajustó la comprobación para usar el origen fijo del manifiesto.

## Validaciones pendientes

- Ejecución de imágenes, Nginx, montajes y redes de Docker con Engine instalado y autorizado.
- T18 en perfiles de Chrome y Edge y enrolamiento de la cuenta B persistente con Windows Hello o llave física.
- E1 externo de URL y mensaje con corpus revisados y autorizados.
