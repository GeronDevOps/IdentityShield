# Dashboard administrativo

Entra por `http://localhost:8080` con la cuenta administrativa ficticia. **Portal de empleados** abre la plataforma de identidades con su propia sesión. El token de la extensión permite consultar su política, analizar un host autorizado y presentar reportes del laboratorio.

## Consultas y métricas

- **Resumen** muestra cinco recuentos y gráficas de actividad y categorías. Las fechas UTC son inclusivas. Las tarjetas y categorías usan todo el intervalo. La serie muestra hasta los últimos 30 días con respecto a la fecha final elegida o al día actual en UTC. El resumen consulta cada 10 segundos con la página visible y respeta el tiempo de inactividad de la sesión.
- **Análisis registrados** y **Riesgo alto** se cuentan desde `analyses`. El análisis de host de la extensión figura en eventos. Cada mensaje ocupa una fila aunque incluya varias URLs. El historial permite abrir razones, versiones, latencia y evidencia.
- **Alertas** cuenta los eventos que se escriben al registrar un análisis de riesgo alto desde la fase 5. La actualización conserva las filas históricas y cuenta sus análisis en las tarjetas correspondientes.
- **Bloqueos confirmados** cuenta eventos de runner con referencia a un caso validado. **Extensión** muestra la política publicada y el historial de reportes. El popup muestra el modo y el estado actual de ese navegador.
- **Sesiones revocadas** cuenta revocaciones por cierre, rotación o acción explícita. **Identidades y sesiones** permite revisar cuentas y revocar sesiones activas del portal.
- **Auditoría** proyecta eventos de acceso, sesión, enrolamiento y exportación. Solo administración puede consultar los identificadores y canales permitidos.

**Fuente** identifica el módulo que escribió el registro. **Origen de datos** distingue entrada manual y laboratorio. Las etiquetas `fixture` y `holdout` corresponden a las corridas experimentales. Una base vacía muestra ceros y estados vacíos. Una falla de BD muestra un error e indica si quedan datos de una consulta anterior.

## Exportación

Las descargas CSV y JSON aplican los filtros activos. Si el intervalo supera 1000 análisis o 5000 eventos, acótalo. La exportación de análisis contiene la entrada redactada, versiones y campos estructurados de la decisión. Las razones y los detalles de enlaces se consultan en el historial. El CSV entrecomilla las celdas y neutraliza prefijos de fórmula. La descarga usa POST de mismo origen, sesión administrativa y CSRF. Cada exportación se registra en auditoría.

## Evidencia de bloqueos

Ejecuta el importador desde la raíz del proyecto con el rol propietario de PostgreSQL y `backend` en `PYTHONPATH`. Usa un JSON del runner T06–T09 y su SHA-256. El importador exige la página de advertencia observada por Chromium, un contador del servidor sin incremento y cero solicitudes para ese identificador. Crea un evento por caso con su referencia.

```powershell
$env:PYTHONPATH = (Join-Path $PWD 'backend')
& ./.venv/Scripts/python.exe -m app.services.lab_evidence extension fase-3-mv3/T06-T09_Chromium_2026-12-04.json 7acaaf71b1e0a44bb5c1501e657b9b942405ad787de5e256731bc8b813e9483b
```

El operador debe custodiar el artefacto producido en la corrida. El hash comprueba la integridad del archivo suministrado. Para corroborar la procedencia se conserva el entorno, el comando y el vínculo con la evidencia del navegador y del contador.

## Registro de experimentos

**Experimentos** lista las corridas importadas. El manifiesto JSON contiene `id` UUID, `protocol_version`, `experiment` (E1–E3), `scenario`, `dataset_kind` (`fixture`, `holdout` o `lab`), `dataset_hash`, `configuration_hash`, `versions`, `started_at`, `finished_at`, `status` y `results`. Cada resultado incluye `case_id`, `expected`, `actual`, `started_at`, `finished_at`, `outcome` (`pass`, `fail` o `indeterminate`) y `evidence_ref` opcional. Los hashes son SHA-256 y las fechas llevan zona horaria. Las referencias son archivos locales bajo `docs/evidence`. Se admiten hasta 5000 casos por corrida.

El comando `python -m app.services.lab_evidence experiment RUTA_RELATIVA SHA256` carga con el rol propietario en una transacción. Repetir el mismo manifiesto es idempotente y reutilizar su UUID con otro hash se rechaza. El administrador puede consultar casos paginados y descargarlos con sus datos de corrida. La ejecución y el cálculo experimental corresponden a la fase 6. La fixture de aceptación del registro se carga en un esquema temporal.

## Retención

Con el rol propietario y las variables de conexión del laboratorio, `python -m app.services.event_retention --days 30` cuenta eventos ordinarios elegibles. Se conservan análisis, identidades, auditoría, resultados experimentales y eventos con evidencia. El operador puede aplicar el borrado explícito de elegibles añadiendo `--apply` tras decidir la retención y respaldar los datos que necesite. La API carece de permiso de borrado sobre eventos.
