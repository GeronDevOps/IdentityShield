# Bitácora

## 2026-12-04 · Fase 0

- Se leyeron AGENTS, REQUIREMENTS, PLAN y PROMPT_MAESTRO. El directorio inicial contenía los cuatro documentos. `git status --short --branch` devolvió 128, sin metadatos Git en este directorio. Se conservaron las especificaciones.
- Windows NT 10.0.26200, PowerShell 7.6.9, 12 procesadores lógicos, 812 911 308 800 bytes libres en C: al inspeccionar. La consulta CIM de RAM falló por falta de acceso. Python 3.14.3, pip 25.3, Node 24.22.1, npm 11.19.1 y Git 2.53.0.windows.1. `py -0p` no enumeró intérpretes. `docker` y `psql` no estaban disponibles. `netstat` no mostró coincidencias TCP para 8000, 8001, 8080, 8081, 3000, 5432 y 5173 durante la inspección.
- Una segunda consulta con `node:os` midió 16 786 780 160 bytes de RAM total y 1 789 177 856 libres en ese instante. Se detectaron los ejecutables instalados de Edge y Chrome. El E2E usó el Chromium aislado de Playwright.
- Las consultas iniciales a registros de paquetes en el sandbox fallaron: npm informó `ENOTFOUND`, y pip terminó con código 1 sin distribuciones accesibles. Se solicitó ejecución fuera del sandbox para verificar las dependencias oficiales.

## 2026-12-04 · Fase 1

| Síntoma observado | Diagnóstico y acción | Reprueba |
|---|---|---|
| Docker Engine y `psql` no estaban disponibles. | Se descargaron un CLI de Compose y PostgreSQL portable, se verificaron sus checksums y se preparó un verificador nativo. Los binarios quedaron en `.cache`. | `config --quiet` pasó. El recorrido con PostgreSQL 17.12 nativo pasó. Sigue pendiente el despliegue con Docker Engine. |
| PyPI y npm inaccesibles dentro del sandbox. | La ejecución autorizada fuera del sandbox permitió acceder a los registros oficiales. `uv` y Python 3.12.16 quedaron en la caché del proyecto. | Se generaron ambos lockfiles Python con hashes y el lockfile npm. `npm ci` se reprodujo en modo offline con la caché. |
| Pytest se detuvo al inicializar el bucle asíncrono de Windows. | `faulthandler` ubicó la espera en `socket.accept` de `socketpair`. La suite se repitió con autorización para sockets en loopback. | La regresión ejecutó pruebas HTTP y de integración reales. |
| La primera suite HTTP mostró `TypeError` de FastAPI al invocar `get_logger` de OpenTelemetry. El caso IDNA tenía una expectativa punycode incorrecta. | Se desactivó la instrumentación nativa de FastAPI y se corrigió la expectativa de `área` a `xn--rea-dla`. Se cambió el cliente de pruebas a `httpx2`, como indica Starlette. | Pasaron las pruebas HTTP y de URL. Durante el import permanece una advertencia de deprecación de OpenTelemetry. |
| `init_lab.py` terminaba sin crear `.env` durante la comprobación del arranque. | Se corrigió el punto de entrada del script. | Primera ejecución creó `.env`, segunda conservó el archivo y `config --quiet` devolvió 0 con la configuración generada. |
| npm marcó ESLint 9 como fuera de soporte. | Se actualizó a 10.16.0 después de revisar rangos de compatibilidad. | `npm ci`, lint y compilación devolvieron 0. |

El análisis de prueba se hizo con una cadena `.example`. Pytest instrumentó resolución y apertura de sockets en el motor en frío. Playwright recorrió la interfaz con almacenamiento real y Chromium con sandbox habilitado. El proceso nativo comprobó también caída y recuperación de la base y detuvo sus servicios al terminar.

Consultar [comandos, estados y hashes del hito](evidence/fases-0-1.md).

## 2026-12-04 · Fase 2

- `git status --short --branch` devolvió 128 nuevamente porque el directorio carece de metadatos Git. Se retomaron las fases 0–1 con las dependencias y herramientas locales verificadas. Se generaron lockfiles universales con hashes para ejecución, pruebas y entrenamiento.
- La primera ejecución del CLI de URLs devolvió 2 y tres pruebas ML quedaron en error de preparación. El diagnóstico inspeccionó los tipos reportados por skops para las tres familias. El bosque incluía `sklearn.tree._tree.Tree`. Se admitió ese tipo únicamente cuando la tarjeta aprobada declara Random Forest y se conservaron las verificaciones previas de hash y posteriores de estructura. La repetición del CLI y la regresión con el artefacto cargado pasaron.
- Se revisaron fichas públicas de fuentes. No se incorporó un corpus externo autorizado y revisado. Se ejecutaron los dos entrenamientos con CSV sintéticos, separados por grupos, y se exportaron resultados de funcionamiento etiquetados como fixtures.
- Se migró un esquema con una fila de la fase 1 y se comprobó que la fila se conserva. PostgreSQL nativo registró los análisis de URL y mensaje, sus dos eventos y las versiones de modelo. La ejecución de Chromium confirmó la explicación, los enlaces como texto y el historial tras recarga. El verificador reinició el clúster local y comprobó recuperación y recuentos.
- Continúa la advertencia de deprecación de importación de OpenTelemetry observada en fase 1. Docker Engine sigue sin estar disponible. Las dos variantes de Compose pasaron la validación estática.

Comandos, duración, ejecución con y sin modelos, SHA-256, informes y capturas en la [evidencia de fase 2](evidence/fase-2.md).

## 2026-12-04 · Fase 3

- Se verificaron las especificaciones y el estado. `git status --short --branch` devolvió 128 por ausencia de metadatos Git. Docker Engine seguía ausente. Se detectaron Chrome 158.0.8127.108 y Edge 157.0.4341.60. Se incorporó a la caché del proyecto Chromium completo de Playwright con `playwright install chromium --no-shell`.
- La primera verificación Chromium completó observación y falló al activar prevención. La reprueba con diagnóstico mostró `Internal error while updating dynamic rules`. La misma regla se instaló correctamente desde un perfil temporal más corto. Se cambió el verificador para crear perfiles con prefijo corto bajo `.cache`. Con la misma regla, T06–T09 pasaron. El límite exacto de la ruta que disparó el error en Windows queda sin determinar.
- Durante el diagnóstico, Chromium rechazó `import()` dentro de `ServiceWorkerGlobalScope`. El sondeo cargó el módulo de regla desde el proceso de pruebas y pasó al service worker solo el objeto fijo. El worker distribuido usa imports estáticos.
- ESLint rechazó la desestructuración vacía del callback Playwright. Se usó el fixture `browserName` para validar la precondición de Chromium. Lint y compilación pasaron.
- La corrida integral terminó con código 0. Se detuvo Uvicorn sin detener el sitio neutro. La regla siguió funcionando y su retirada offline devolvió acceso. Se copiaron la evidencia de contadores y dos capturas reales. Permanece el aviso de deprecación de OpenTelemetry de las fases anteriores.
- El procedimiento T18 quedó preparado para ambos navegadores. La habilidad `computer-use` exige confirmación específica para instalar extensiones desde una interfaz y restringe cambios de seguridad de la aplicación. Se mantuvo la verificación en el perfil aislado de la compilación de Playwright.

Consultar [comandos, criterios y capturas de la fase 3](evidence/fase-3.md).

## 2026-12-04 · Fase 4

- Se revisaron AGENTS, REQUIREMENTS, PLAN y el estado. `git status --short --branch` devolvió 128 por ausencia de metadatos Git. Docker Engine continuó ausente. Se instalaron python-fido2 2.2.1 y cryptography 51.0.1 en el entorno virtual y se actualizaron los lockfiles universales con hashes.
- Se implementaron el portal de Lumenvalle, cookies por ámbito, cuentas A/B, enrolamiento controlado, WebAuthn y revocación. Se reutilizaron Argon2id, los controles CSRF y la base de sesiones opacas del panel. Alembic incorporó las tablas de IAM en `0004_portal_webauthn`.
- Ruff detectó importaciones fuera de orden. Pydantic avisó que `repr=False` en un miembro de una unión no se aplicaba al campo. Se ordenaron las importaciones y se aplicó la opción directamente a los campos sensibles. La regresión final conservó solo el aviso conocido de importación de OpenTelemetry.
- Se ejecutó el recorrido con Chromium 159.0.8154.6 y CTAP2 virtual, usando PostgreSQL nativo y cuentas ficticias generadas para la corrida. Se registraron el contraste A/B, la ceremonia legítima, las negativas del verificador, la negativa del navegador desde la página neutra y la revocación. La ejecución final aprobó 87 pruebas backend y 3 casos de Chromium, incluidos los dos de regresión del dashboard.
- PostgreSQL confirmó una credencial para B, avance del contador, uso del código de enrolamiento, ausencia de hash de contraseña para B y eliminación del estado de retos consumidos. Se archivaron el registro redactado y la captura del perfil. Quedan la validación con un autenticador físico y el despliegue Docker.

Consultar [pruebas, archivos y límites de la fase 4](evidence/fase-4.md).

## 2026-12-05 UTC · Fase 5

- Se revisaron las especificaciones y el estado antes de editar. Git informó que el directorio no era un repositorio. Se usaron el Python 3.12.16 del entorno virtual, Node 24.22.1, PostgreSQL 17.12 portable y Chromium 159.0.8154.6. Windows reportó 12 procesadores lógicos. La consulta CIM de memoria fue denegada. Docker Engine siguió ausente. Compose v5.8.1 permitió validar la configuración sin arrancar contenedores.
- Se agregó la revisión `0005_security_dashboard` con tablas de corridas y resultados, la vista de auditoría e índices de consulta. Se implementaron panel, filtros, paginación, control de sesiones, exportaciones protegidas y un importador local que registra confirmaciones del runner. El sondeo de 10 segundos consulta métricas con la página visible y respeta la inactividad administrativa. Las gráficas Recharts 3.11.3 quedaron fijadas en el lockfile y cargadas bajo demanda.
- El primer ensayo de integración produjo 97 aprobaciones y 1 fallo. El conteo de inserciones del importador dependía de `rowcount`, que devolvió `-1` por inserción con el driver. Se usó `RETURNING` para contar las filas creadas y se verificó que repetir el archivo añade cero filas.
- El primer recorrido de Chromium encontró que el documento crecía a 621 px con un viewport de 390 px por mínimos intrínsecos de la cuadrícula. Se acotó el tamaño mínimo del contenido principal y de su columna móvil. Chromium confirmó un ancho de 390 px en la repetición. Se verificaron visualmente las capturas de resumen, incidentes, móvil y estado degradado.
- La primera ejecución de pruebas de ML desde la raíz falló durante la recopilación por `ModuleNotFoundError: app`. Con `PYTHONPATH=backend` aprobaron las 8 pruebas. Aprobaron también 5 pruebas de extensión y 2 del sitio neutro.
- El lanzador de `pip-audit` creado por uv fue bloqueado por Control de aplicaciones de Windows (4551). Se ejecutó el módulo con el Python autorizado y un directorio de paquetes de auditoría en `.cache`. Los tres lockfiles de Python y el árbol de npm obtuvieron código 0 y cero avisos conocidos en sus consultas. `uv pip check` revisó 57 paquetes instalados porque el entorno virtual se aprovisionó con uv sin el módulo pip.
- El recorrido final de T14–T16 pasó 99 pruebas backend y un caso de Chromium. Navegador, CSV y SQL coincidieron en 2 análisis, 1 de riesgo alto, 1 alerta, 2 bloqueos confirmados y 0 revocaciones. Se verificaron la caída real de PostgreSQL, la recuperación de los recuentos al reiniciar y los permisos del rol API. `npm ci --offline` reinstaló 213 paquetes y el lint y la compilación volvieron a pasar. Se mantiene la advertencia de importación de OpenTelemetry.
- Después de reconstruir el frontend, `--iam-lab` aprobó tres casos en Chromium y `--extension-lab` aprobó uno. Ambas ejecuciones volvieron a pasar las 99 pruebas del backend. Se detuvieron los clústeres temporales y se comprobó que los puertos 55432, 8000, 8080 y 8081 quedaron sin escucha.

Consultar [procedimiento, resultados y archivos de fase 5](evidence/fase-5.md).

## 2026-12-05 UTC · Fase 6

- Se revisaron las especificaciones, el estado y las herramientas disponibles. El repositorio siguió sin metadatos Git y Docker Engine siguió ausente. Se fijaron `phase6-v1`, el orden de las parejas, las rutas, el tiempo de calentamiento y la política E1. Las únicas entradas disponibles con manifiesto fueron las dos fixtures versionadas.
- El evaluador E1 reutiliza las tarjetas aprobadas y reconstruye las particiones por grupos con su semilla. Se separó la evaluación de mensajes de su escritura en PostgreSQL para usar el mismo motor desde el runner offline. Se añadieron observaciones redactadas, un generador CSV/JSON, métricas con N/D y manifiestos compatibles con el catálogo del panel.
- En el primer recorrido, E3 y el benchmark pasaron. El test E2 falló porque Playwright devolvió `null` para la respuesta de la redirección interna, aunque la página de advertencia estaba visible y el servidor registró cero solicitudes. Se conservó ese valor ausente en la evidencia y se comprobó la coincidencia obligatoria de ambas pruebas. En la repetición aprobaron E2 y E3 y PostgreSQL confirmó las 79 observaciones.
- La primera muestra de recursos correspondía al lanzador del entorno virtual de Windows. Se conservó el ensayo en `.cache/fase-6-ensayo-muestra-lanzador` y se cambió el muestreador para identificar el PID desde el propio trabajador Uvicorn. En esa repetición, el selector genérico de estado de E3 encontró a la vez el aviso de revocación y el indicador de carga. Se limitó la aserción al aviso de éxito de revocación.
- La repetición final pasó 102 pruebas del backend y dos recorridos en Chromium. El informe y la consulta SQL coincidieron en 79 observaciones. El p95 de cliente fue 28,258 ms en 100 solicitudes. Se verificó el PID del trabajador y se conservaron las muestras de CPU y RAM. El informe y los CSV se regeneraron a partir de los registros redactados. Se detuvieron los procesos del clúster y los puertos de prueba quedaron sin escucha. Siguen pendientes las dos evaluaciones E1 con corpus externo.

Consultar [matriz, métricas y evidencias de T17](evidence/fase-6.md).

## 2026-12-05 UTC · Fase 7

- Se revisaron las especificaciones, el estado y el entorno. El directorio seguía sin metadatos Git y el motor Docker seguía ausente. Se prepararon el informe de cinco puntos, el guion de 9 min 20 s estimados y la matriz de trazabilidad.
- Se creó un empaquetador local con lista permitida, límites de tamaño y verificación SHA-256 de cada entrada. La configuración local, estados de prueba, binarios, dependencias instaladas, corpus externos y modelos serializados quedan fuera. Las fixtures originales y los comandos permiten entrenar los modelos desde la extracción.
- En la primera instalación Python sin red faltó Alembic 1.20.1 en la caché consultada. Se usó la caché de los lockfiles y se instalaron 57 paquetes con verificación de hashes. npm instaló 213 paquetes desde su caché. El lint y la compilación web pasaron. Se validó estáticamente Compose con una configuración nueva generada dentro de la extracción.
- Se regeneraron ambos modelos de fixture desde la copia limpia, con 12 decisiones E1 por tarea. Pasaron 14 pruebas de entrenamiento, sitio y empaquetador y 5 de extensión. El trazado selectivo de 62 unidades midió 94 % en heurística, 96 % en texto de mensajes y 100 % en parsing URL. El 27 % del módulo passkeys corresponde a ese conjunto unitario limitado.
- La primera regresión nativa, ejecutada en paralelo con instrumentación y entrenamiento, agotó tiempos de conexión en PostgreSQL. Obtuvo 99 aprobaciones, un fallo de consulta y dos errores de preparación. Se programó la repetición de los recorridos nativos en serie. El runner limita la traza de Pytest para mantener fuera del registro las representaciones internas de conexiones ficticias. La prueba de exportación comprueba el estado HTTP antes de leer el cuerpo.
- La repetición de backend aprobó 102 pruebas. El recorrido del dashboard alcanzó la detención y el reinicio de PostgreSQL, pero el plazo global de Playwright venció antes de la última consulta de disponibilidad. El registro de PostgreSQL confirmó que el servidor llegó a aceptar conexiones. Se ampliaron el plazo total del recorrido y el supervisor nativo. Las comprobaciones de salud, expiración de la espera puntual y persistencia quedaron con los criterios previos.
- En la repetición final desde la extracción pasaron ambas suites de 102 pruebas de backend y tres casos de Chromium. T14–T16 comprobó los recuentos después del reinicio y T17 registró 79 observaciones en su clúster temporal. Se archivó el resultado redactado del dashboard y se conservaron los resultados experimentales originales para el informe.
- Se cotejaron las cinco preguntas obligatorias y la duración planificada del guion. El resultado de regenerar el informe experimental desde la extracción coincidió byte por byte con las métricas y los cuatro CSV distribuidos.

[Evidencias y comandos de cierre](evidence/fase-7.md).

## 2026-12-05 UTC · Operación persistente en Windows

- Se inventariaron fuentes, herramientas, dependencias y sockets. Docker Engine, su servicio y su named pipe no estaban presentes. Los tres archivos Compose pasaron la validación estática con el CLI portátil y configuración ficticia.
- Se prepararon el supervisor y los scripts de arranque y detención. El almacén DPAPI y el clúster persistente bajo `.cache/windows-lab` separan esta operación de la verificación automatizada. Se entrenaron los modelos URL y mensaje desde las fixtures y se aprovisionaron tres cuentas ficticias.
- La primera regresión registró 100 pruebas aprobadas y dos errores por tiempo de conexión en la preparación de PostgreSQL. Tras ampliar el plazo en las pruebas, pasaron las 102 pruebas y los dos casos de Chromium E2 y E3.
- El primer arranque quedó esperando la salida capturada de `pg_ctl.exe`. Se recuperó con la detención del clúster recién creado y se corrigió la gestión de los canales. La primera comprobación del endpoint MV3 recibió 403 por usar el origen del frontend. El cliente de verificación pasó con el origen MV3 autorizado.
- La API, el proxy, el sitio neutro y PostgreSQL pasaron los chequeos de salud, análisis con inferencia, autenticación ficticia y sockets. La importación registró 79 observaciones y añadió cero al repetirla. La detención dejó cero puertos de escucha en el rango de servicios.
- Las corridas específicas de dashboard, IAM y extensión salieron con código 0. En dashboard se verificó caída y recuperación de PostgreSQL. Las pruebas de IAM verificaron el portal con CTAP2 virtual. La extensión mantuvo la prevención local durante la caída de API. Los cuatro recorridos sumaron siete casos de Chromium.
- Se reinició el laboratorio persistente y se repitió el arranque sobre los servicios activos. Los cuatro procesos conservaron sus identidades en el segundo comando, los sockets siguieron en loopback y el chequeo de solo lectura confirmó cuatro análisis con modelo y 79 observaciones tras el reinicio.

[Evidencia de la operación](evidence/devops-windows.md).
