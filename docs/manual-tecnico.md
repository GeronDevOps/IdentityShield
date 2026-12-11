# Manual técnico

## Contratos disponibles

Todas las rutas se prefijan con `/api/v1`. OpenAPI se entrega como JSON local en `/openapi.json`.

| Método y ruta | Acceso y resultado |
|---|---|
| GET `/health` | Público en loopback, comprueba el proceso |
| GET `/ready` | Público en loopback, comprueba BD, migración y política |
| POST `/auth/login` | Origen exacto, JSON y límite de intentos. Devuelve identidad y CSRF, establece una cookie de sesión |
| GET `/auth/me` | Administrador con sesión vigente |
| POST `/auth/logout` | Sesión administrativa, origen exacto y `X-CSRF-Token`, revoca la sesión |
| POST `/analysis/url` | Sesión administrativa, origen, CSRF, JSON `{"url":"…"}` y tasa acotada. Devuelve `201` después de confirmar la transacción |
| POST `/analysis/message` | Mismos controles que el análisis URL, con JSON `{"text":"…"}`. Devuelve `201` después de confirmar la transacción |
| GET `/analysis/url?limit=20&offset=0` | Historial administrativo de URLs manuales. `limit` de 1 a 100 y `offset` no negativo |
| GET `/analysis/history?limit=20&offset=0` | Historial administrativo unificado de URLs y mensajes |
| GET `/dashboard/summary` | Conteos reales de todos los análisis y de los de riesgo alto |
| GET `/dashboard/overview`, `/dashboard/analyses` | Resumen ampliado e historial filtrados |
| GET `/events`, `/events/{id}`, `/audit` | Eventos y auditoría de administración |
| GET `/dashboard/extension/policy`, `/admin/portal/identities`, `/dashboard/portal/sessions` | Política publicada, identidades y sesiones de administración |
| GET `/experiments`, `/experiments/{id}/results` | Corridas registradas y casos paginados |
| POST `/dashboard/metrics/export/{format}`, `/dashboard/analyses/export/{format}`, `/events/export/{format}`, `/experiments/{id}/export/{format}` | Descarga administrativa CSV/JSON con CSRF y auditoría |
| GET `/extension/policy` | Token de extensión vigente, devuelve únicamente la política de navegación del laboratorio |
| POST `/extension/analysis/host` | Mismo token, admite `{"host":"127.0.0.1"}` o `{"host":"localhost"}` |
| POST `/extension/events` | Mismo token, acepta estados de instalación o retirada y deduplica por cliente e identificador de evento |

Escenario local de un solo worker. El límite de login es 8 por minuto y el de análisis, compartido por URLs y mensajes, es 120 por minuto. Los endpoints de la extensión comparten su propio límite de 60 por minuto. El backend admite un cuerpo de hasta 16 KiB en login, URL y extensión, y hasta 128 KiB en mensajes para permitir Unicode codificado como JSON. La URL admite hasta 2048 puntos de código y el mensaje hasta 10 000. Se inspeccionan hasta 20 candidatos de URL por mensaje. La sesión caduca a las 8 horas o tras 30 minutos de inactividad. La latencia del resultado mide desde el inicio del parsing hasta la decisión y la preparación del registro.

## Política y redacción

La migración `0001_phase1` define `url-policy-1.0.0`. La heurística `url-1.0.0` suma señales y satura en 100. Los rangos 0–24, 25–54 y 55–100 corresponden respectivamente a bajo, medio y alto. Los pesos y umbrales se validan al leer la política. Un cambio requiere una versión nueva mediante migración. El alcance `full_url` expresa la entrada manual. El motor examina la ruta por términos de autenticación y la longitud total para su señal de tamaño. Los términos de usuario, query y fragmento quedan fuera del vocabulario del motor. Los únicos términos devueltos en las razones provienen del catálogo de reglas. El puntaje es heurístico.

IDNA se procesa con UTS #46 y la copia local de Public Suffix List identifica sufijos públicos y privados. Para sufijos sin entrada se usa la regla predeterminada `*`, que cubre `.example`. IP y `localhost` carecen de dominio registrable. Se rechazan espacios, controles, barras invertidas, escapes malformados, puertos no válidos y formas ambiguas de IP. La comparación con marcas ficticias usa etiquetas completas, prefijo/sufijo con guion o distancia de edición uno para inserción, borrado o sustitución. Un fallo al cargar política produce `503`.

La heurística `message-1.0.0` suma solicitud de credenciales (35), urgencia (18), amenaza (22) y discrepancia entre un dominio visible en Markdown y el destino (30). Incorpora el máximo puntaje de las URLs del mensaje, satura en 100 y usa los umbrales de la política vigente. Un mensaje sin señales ni contexto suficiente queda indeterminado y recomienda advertir. Se conserva un análisis por mensaje con los orígenes de URLs válidas y la cantidad de candidatos inválidos o truncados. Su evento de análisis se guarda junto con una alerta cuando el resultado es de riesgo alto. [Entrenamiento, carga y fusión](ml.md).

## Laboratorio persistente en Windows

El [arranque nativo](../README.md#arranque-persistente-en-windows) usa el clúster de `.cache/windows-lab/postgres`, cuya base `identityshield` escucha en `127.0.0.1:55433` con autenticación SCRAM. Alembic usa el rol propietario y la API opera con el rol limitado. El supervisor mantiene los procesos después de que termina el comando de arranque. Conserva los logs y los datos al detenerse. Si queda un PostgreSQL huérfano tras un cierre forzado, el script de detención consulta solo el directorio del clúster administrado. Corrige cualquier conflicto de puertos identificando primero el proceso propietario.

Se usa el frontend compilado mediante Vite Preview en 8080, Uvicorn en 8000 y el servidor neutro en 8081. Los cuatro procesos escuchan exclusivamente en IPv4 loopback. La API analiza entradas como texto. El modo nativo no agrega una política de cortafuegos al equipo. Docker Compose usa una red interna para la API y PostgreSQL.

El primer arranque genera secretos ficticios con el generador seguro de Python y cifra los valores persistentes mediante DPAPI con el usuario de Windows. `access`, `enrollment` y los comandos para tokens requieren una terminal interactiva. Los artefactos fixture se entrenan con semilla 1729 y la API comprueba los hashes conservados en el almacén al cargarlos. El README documenta los comandos de operación y el recorrido de demostración.

## Verificación nativa opcional en Windows

Prepara el entorno virtual del backend, ejecuta `npm ci`, `npm run build` e instala Chromium para Playwright en una caché local. Descarga el ZIP de PostgreSQL 17 para Windows del distribuidor, verifica el SHA-256 publicado y extrae los binarios en `.cache`. Ejecuta desde la raíz con los puertos 55432, 8000 y 8080 libres. [Binarios y checksums de EDB](https://www.enterprisedb.com/download-postgresql-binaries).

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD/.cache/browsers"
& ./frontend/node_modules/.bin/playwright.cmd install chromium --only-shell
& ./.venv/Scripts/python.exe scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers
```

El verificador crea un clúster de PostgreSQL dedicado bajo `.cache`, migra, ejecuta Pytest y prueba la compilación web servida por Vite Preview a través de Uvicorn. Usa sesiones, roles de BD y almacenamiento reales. Detén primero el laboratorio persistente para que el verificador pueda usar 8000, 8080 y 8081. El recorrido base verifica salud durante caída y confirma los registros después de reiniciar PostgreSQL. Para probar con los dos modelos fixture agrega `--ml-smoke-root ml/artifacts/ensayo-local` después de ejecutar los entrenamientos del manual de ML. Conserva el diagnóstico del verificador en `.cache` y detiene sus procesos al finalizar. La reproducción de Nginx, las reglas de red interna y los montajes requieren la prueba con Compose.

Agrega `--dashboard-lab` para verificar filtros, CSV, comparación SQL e interrupción y recuperación de BD. El panel acepta `start` y `end` en UTC, `source`, `severity`, `mode` y `dataset`. La paginación admite `limit` de 1 a 100 y `offset` de 0 a 100 000. El panel admite 180 solicitudes por minuto y las exportaciones consumen un presupuesto adicional de 12 por minuto. [Importación y retención](dashboard.md).

La opción `--experimental-lab` prepara T17 con perfiles separados, registra E2/E3 y la latencia, y verifica el catálogo de observaciones en PostgreSQL. Usa `--e1-input` para incorporar un holdout ya evaluado y `--experiment-output` para elegir una carpeta nueva de evidencia. [Comandos y esquema de resultados](evaluacion.md).

Tras verificar Pytest, `--skip-backend-suite` permite ejecutar otro recorrido de navegador sin repetir la suite de backend. El verificador sigue creando un clúster separado y usa PostgreSQL real en cada recorrido. [Resultados de los recorridos](evidence/devops-windows.md#regresión-automatizada).
