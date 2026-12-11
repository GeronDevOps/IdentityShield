# IdentityShield

Laboratorio defensivo para el trabajo final individual de Seguridad Informática de la Universidad de Pamplona. Permite iniciar sesión como administrador ficticio, analizar URLs y mensajes con señales explicables y recuperar resultados redactados desde PostgreSQL. La clasificación mediante ML se activa con modelos locales de procedencia comprobada.

## Arranque persistente en Windows

La instalación nativa usa Python 3.12 en `.venv`, Node 24 con las dependencias del frontend, y PostgreSQL 17 portátil. El arranque comprueba los requisitos, compila el frontend, entrena dos modelos a partir de las fixtures en el primer uso, inicia PostgreSQL, aplica Alembic y prepara `admin_lab`, `cuenta_a` y `cuenta_b`.

### Preparar una copia nueva

Si estos componentes ya existen en el equipo, pasa al arranque. Para una copia nueva, prepara Python 3.12, Node 24 y el ZIP oficial de PostgreSQL 17 para Windows. Comprueba el SHA-256 publicado y extrae el ZIP para que `pg_ctl.exe` se encuentre en `.cache/postgresql/pgsql/bin`. Esta ruta usa binarios portátiles y una cuenta de Windows sin privilegios administrativos. [Binarios y checksums del distribuidor](https://www.enterprisedb.com/download-postgresql-binaries).

Desde la raíz del repositorio, con Python y Node ya disponibles, prepara las dependencias locales.

```powershell
py -3.12 -m venv .venv
& ./.venv/Scripts/python.exe -m pip install --require-hashes -r backend/requirements-test.lock -r ml/requirements.lock
npm.cmd --prefix frontend ci
```

### Iniciar, verificar y detener

```powershell
& ./scripts/Start-IdentityShield.ps1
& ./.venv/Scripts/python.exe scripts/windows_lab.py status
& ./.venv/Scripts/python.exe scripts/check_windows_lab.py --read-only
```

Al terminar, detén los cuatro procesos con este comando.

```powershell
& ./scripts/Stop-IdentityShield.ps1
```

El arranque espera a que PostgreSQL, la API, el proxy web y el sitio neutro respondan. La detención conserva la base y los modelos en `.cache/windows-lab`. El almacén DPAPI está vinculado al usuario de Windows. Usa la misma cuenta de Windows para los siguientes arranques. El clúster nativo es independiente de Compose y conserva el `.env` existente. Consulta `status` y los archivos `api.log`, `web.log`, `neutral.log` y `postgres.log` en el directorio de estado si falla el arranque. [DPAPI de Windows](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata).

| Servicio | Dirección local |
|---|---|
| Panel de administración | [http://localhost:8080/](http://localhost:8080/) |
| Portal y passkeys | [http://localhost:8080/portal](http://localhost:8080/portal) |
| API y esquema OpenAPI | [Salud](http://127.0.0.1:8000/api/v1/health) · [Readiness a través del proxy](http://localhost:8080/api/v1/ready) · [OpenAPI](http://localhost:8080/api/v1/openapi.json) |
| Sitio neutro de navegación | [Control legítimo](http://127.0.0.1:8081/legitimo) · [Contadores](http://127.0.0.1:8081/evidence) |
| PostgreSQL | `127.0.0.1:55433`, base `identityshield` |

Accede al panel y al portal con el nombre `localhost` para mantener el origen y RP ID de WebAuthn. Muestra las contraseñas ficticias únicamente en una terminal interactiva que controles. Solicita el código de B justo antes de enrolar la passkey. Dura 15 minutos y se usa una sola vez.

```powershell
& ./.venv/Scripts/python.exe scripts/windows_lab.py access
& ./.venv/Scripts/python.exe scripts/windows_lab.py enrollment
```

Usa `admin_lab` en el panel. En el portal, entra con la contraseña de `cuenta_a`. Para `cuenta_b`, elige **Registrar passkey**, introduce el código y acepta la verificación del autenticador. Cierra la sesión y vuelve a entrar mediante **Passkey**. Guarda las contraseñas y el código fuera de las capturas o de la pantalla compartida. [Flujo y controles de IAM](docs/portal-iam.md).

### Preparar Chrome y Edge

En un perfil de laboratorio, abre `chrome://extensions` en Chrome o `edge://extensions` en Edge. Activa **Modo de desarrollador**, selecciona **Cargar descomprimida** y elige el directorio `extension` del repositorio. El identificador esperado en ambos es `lfnpgefhclgbmaohidcoehoochpdimnm`. Emite un token distinto para cada perfil y pégalo en su popup antes de pulsar **Conectar**.

```powershell
& ./.venv/Scripts/python.exe scripts/windows_lab.py issue-extension chrome_lab
& ./.venv/Scripts/python.exe scripts/windows_lab.py issue-extension edge_lab
& ./.venv/Scripts/python.exe scripts/windows_lab.py revoke-extension UUID_DEL_CLIENTE
```

El token dura ocho horas. Conserva el UUID para revocarlo y usa una terminal interactiva para ver el valor. El último comando se usa al terminar. [Prueba de observación, prevención y retiro](docs/extension.md#instalar-manualmente-en-chrome-y-edge-t18).

### Demostración local

1. Inicia el laboratorio y muestra `/api/v1/ready`. Entra al panel y analiza `https://nubaluna.example/` como texto y un mensaje ficticio con ese enlace. Muestra las señales, la etiqueta del modelo de fixture y la fila persistida sin abrir el enlace.
2. Conecta la extensión y abre `http://127.0.0.1:8081/riesgo?case=manual-a` en observación. Anota el contador. Activa prevención y repite con `case=manual-b`. La comprobación exige la advertencia en el navegador y un delta de cero en `/evidence`. Muestra que `/legitimo` sigue accesible y vuelve a observación.
3. En el portal abre el espacio ficticio con la cuenta A. Prueba el mismo valor ficticio para B y muestra el rechazo. Entra con la passkey de B. Revoca la sesión desde el portal o el panel y vuelve a consultar el espacio protegido.
4. Exporta el resumen o historial desde el panel y muestra los resultados de E1, E2 y E3 con sus denominadores. Revela solo resultados redactados y mantén fuera de la presentación las credenciales. [Guion y materiales](docs/reports/guion-sustentacion.md).

Para cargar la corrida redactada que acompaña al repositorio en una base nueva, ejecuta `& ./.venv/Scripts/python.exe scripts/windows_lab.py import-report devops-windows-e2e` con el laboratorio iniciado. Repetir la importación conserva un solo registro por observación. [Resultados de la corrida](docs/evidence/devops-windows-e2e/report.md).

Para ejecutar la comprobación operativa completa, omite `--read-only` en `check_windows_lab.py`. Esto registra dos análisis sintéticos y revoca las sesiones y el cliente temporal que creó. Antes de ejecutar las pruebas automatizadas que inician su propio clúster, detén el laboratorio de Windows para liberar los puertos HTTP. [Comandos de pruebas](docs/manual-tecnico.md#verificación-nativa-opcional-en-windows).

## Requisitos para Docker Compose

- Docker Engine 28.0.0 o posterior con Compose v2 o posterior en Linux, o un Docker Desktop que incluya ese motor y use contenedores Linux en Windows. Debe estar disponible el puerto TCP 8080 en `127.0.0.1`. [Publicación de puertos en Docker](https://docs.docker.com/engine/network/port-publishing/).
- Python para generar `.env`. Las pruebas del backend utilizan Python 3.12 y las del frontend, Node 24 LTS.
- Usa cuentas y dominios ficticios del laboratorio. Escribe `localhost:8080` para que coincida con el origen de autenticación configurado. En HTTP loopback la cookie usa `HttpOnly` y `SameSite=Strict`. El atributo `Secure` se activa cuando el origen se configura en HTTPS.

## Arranque con Docker Compose

Desde la raíz, usa `python3` en Linux si el ejecutable se llama así.

```shell
python scripts/init_lab.py
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
python scripts/init_lab.py --admin-password
docker compose run --rm migrate python -m app.auth.provision admin_lab
```

El generador muestra una contraseña ficticia nueva. Introdúcela cuando el comando de aprovisionamiento la solicite con entrada oculta. `.env` contiene las contraseñas de PostgreSQL generadas localmente. `config --quiet` valida el archivo sin mostrarlas. Si el administrador ya existe, el comando conserva la cuenta y su configuración.

Abre [el laboratorio local](http://localhost:8080) e inicia sesión. Escribe `https://nubaluna.example/` en **Analizador de URLs** o pega un texto ficticio en **Analizador de mensajes**. La vista muestra el puntaje, las razones activadas y la recomendación de la política. Los enlaces se muestran como orígenes redactados y el texto original se descarta. Cada mensaje cuenta una sola vez en el historial, aunque incluya varias URLs. La recomendación de bloqueo describe la política del motor y la evidencia es un análisis registrado.

```shell
curl --fail http://localhost:8080/api/v1/health
curl --fail http://localhost:8080/api/v1/ready
docker compose run --rm tests
docker compose down
```

`health` comprueba el proceso API y `ready` comprueba PostgreSQL, la revisión de Alembic y la política vigente. `down` conserva el volumen. Para recuperar un servicio detenido, ejecuta `docker compose up -d` y consulta `docker compose ps -a`. Localiza los fallos con `docker compose logs migrate api web`. Conserva el `.env` asociado al volumen, porque la inicialización de PostgreSQL configura las credenciales una sola vez.

## Pruebas por componente

### Backend sin PostgreSQL

```shell
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r backend/requirements-test.lock
cd backend
../.venv/bin/python -m pytest -q -m 'not postgres'
../.venv/bin/python -m ruff check .
../.venv/bin/python -m alembic upgrade head --sql
```

En PowerShell sustituye `.venv/bin/python` por `.venv/Scripts/python.exe`. Para las pruebas de integración usa `docker compose run --rm tests` o el verificador nativo que se describe en el manual técnico. Cada prueba de integración trabaja en un esquema temporal que crea para sí misma.

### Frontend

```shell
cd frontend
npm ci
npm run lint
npm run build
npx playwright install chromium --only-shell
```

Para comprobar el recorrido real deja Compose activo, habilita `IDENTITYSHIELD_E2E=1` y proporciona `IDENTITYSHIELD_E2E_USERNAME` y `IDENTITYSHIELD_E2E_PASSWORD` con una cuenta ficticia mediante variables de la sesión de pruebas. Ejecuta `npm run test:e2e` desde `frontend`. El test utiliza Chromium local, exige `isSecureContext` y verifica análisis, redacción, historial tras recarga y cierre de sesión. Si el laboratorio se inició con modelos de fixture, agrega `IDENTITYSHIELD_E2E_EXPECT_FIXTURE=1`. La salida se guarda en `frontend/test-results/`. Sin las tres variables iniciales los casos se omiten y Playwright lo indica.

## Clasificación local y evaluación

El [manual de ML](docs/ml.md) describe cómo entrenar los cinco modelos requeridos, reproducir métricas por tarea y aprovisionar un artefacto con hash aprobado mediante `compose.ml.yaml`. El despliegue base aplica la heurística. Los modelos entrenados con fixtures requieren activación explícita y se identifican como de prueba. El [contrato de datos](ml/datasets/README.md) detalla los archivos autorizados requeridos para completar la evaluación científica.

El [protocolo experimental](docs/protocolo-experimental.md) describe E1–E3. El [manual de evaluación](docs/evaluacion.md) documenta el runner local, la descarga de resultados redactados y su registro en PostgreSQL.

## Extensión MV3 y sitio neutro

El [manual de la extensión](docs/extension.md) explica cómo añadir el sitio neutro de loopback al despliegue, emitir un token restringido, instalar la extensión en perfiles de laboratorio y reproducir la prueba con dos fuentes de evidencia. El modo inicial es observación. La prevención se activa explícitamente desde el popup.

## Portal de empleados

El [manual de IAM](docs/portal-iam.md) describe las dos cuentas ficticias, el acceso en `/portal`, el registro con passkey y la revocación de sesiones. El registro inicial de B utiliza un código temporal emitido por un operador local.

## Dashboard administrativo

Consulta el resumen y sus gráficas, filtra análisis y eventos, revisa la política de extensión, administra sesiones y exporta registros. El [manual del dashboard](docs/dashboard.md) describe las métricas, la retención y el registro de evidencia y corridas. Para verificar T14–T16 en Windows con PostgreSQL nativo, agrega `--dashboard-lab` al [verificador del manual técnico](docs/manual-tecnico.md#verificación-nativa-opcional-en-windows).

## Documentación y continuidad

- [Entrega, archivo y reproducción desde una extracción](docs/entrega.md) · [Informe final](docs/reports/informe-final.md) · [guion de sustentación](docs/reports/guion-sustentacion.md).
- [Estado actual](PROJECT_STATUS.md) y [evidencias](docs/evidence/index.md).
- [Arquitectura](docs/architecture.md), [base de datos](docs/database.md), [amenazas](docs/threat-model.md), [riesgos](docs/riesgos.md) y [trazabilidad académica](docs/trazabilidad.md).
- [Manual técnico](docs/manual-tecnico.md), [manual de usuario](docs/manual-usuario.md) y [protocolo experimental](docs/protocolo-experimental.md).
- [Decisiones](docs/decisiones.md), [bitácora](docs/bitacora.md) y [fases previstas](PLAN.md).
# IdentityShield
