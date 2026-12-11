# PLAN.md — Plan incremental de implementación

## Estrategia
Proyecto individual. Primero un recorrido vertical funcional, luego ML, extensión, IAM y evaluación. Este plan no supone una fecha de entrega ni recursos concretos; ajustar según inspección. No quitar módulos obligatorios para aparentar finalización. Reducir complejidad no esencial (sin microservicios, GPU, APIs pagas, OCR, QR o SIEM). Cada hito tiene una puerta de aceptación, comandos reales y evidencias. Los comandos son contratos a implementar, no archivos ya existentes.

## Estructura objetivo
```
IdentityShield/
  AGENTS.md
  REQUIREMENTS.md
  PLAN.md
  PROMPT_MAESTRO.md
  PROJECT_STATUS.md
  README.md
  .env.example
  .gitignore
  compose.yaml
  backend/
    app/{api,core,models,schemas,repositories,services,detection,auth,experiments}/
    app/main.py
    alembic/
    pyproject.toml
    requirements.lock
    tests/{unit,integration,security}/
  frontend/
    src/{components,pages,api,features,types}/
    package.json
    package-lock.json
  extension/
    manifest.json
    service-worker.js
    popup/
    warning/
    rules/
    tests/
  ml/
    src/
    configs/
    datasets/{README.md,fixtures/}
    artifacts/  # gitignore: modelos generados localmente
    tests/
  lab/
    neutral-site/  # sin formularios; contador de solicitudes local
    fixtures/
    scenarios/
  scripts/
  tests/e2e/
  docs/
    architecture.md
    database.md
    threat-model.md
    riesgos.md
    trazabilidad.md
    bitacora.md
    decisiones.md
    manual-tecnico.md
    manual-usuario.md
    protocolo-experimental.md
    evidence/index.md
    reports/
```

## Fase 0 — Preparación y diseño
- Inspeccionar herramientas/recursos, puertos, repo y restricciones. Crear árbol y documentación base, modelo de amenazas, diagramas Mermaid, matriz de riesgos, decisiones y estado. Revisar contratos. Seleccionar versiones compatibles y registrar fuentes. Planificar dependencias y pruebas.
- Configurar Git ignore, variables, scripts y entorno local sin exposición pública. Si entorno no tiene Docker/Node, registrar bloqueo; preparar archivos y pruebas independientes sin exigir privilegios. No instalar globalmente ni alterar host sin autorización.
- Puerta: arquitectura coherente, permisos/alcance documentados, versiones y plan reproducible. Evidencia: inspección y configuración no sensible. Requisitos: RNF01/RNF07.

## Fase 1 — MVP vertical (RF01 + base RF07)
- Compose con PostgreSQL, migraciones, FastAPI, proxy/front y healthchecks. Crear modelos de usuarios, análisis, eventos y política; autenticación básica segura para administrar; secrets locales generados, sin contraseña fija en repo. Implementar análisis URL estático, redacción y reglas versionadas. UI inicial con formulario y tabla de resultados reales.
- Implementar tests unitarios de parsing/heurística/redacción y de persistencia; confirmar no egress durante análisis. Crear README de arranque.
- Puerta: un análisis desde UI produce resultado explicable, registro persistente y actualización de vista. T01/T02/T14/T15 según alcance. Evidencia: consola/registro/captura real. Si Docker no disponible, tests unitarios y validación PostgreSQL pendiente; no simular persistencia en la demostración.

## Fase 2 — ML y mensajes (RF02/RF03)
- Obtener dataset autorizado como cadenas estáticas, documentar licencia y procedencia; no visitar URLs. Crear fixtures separadas, validación de formato, deduplicación, split agrupado, pipelines, búsqueda acotada de hiperparámetros, model cards y exportación de resultados. Comparar SVM, regresión logística y RF de URL; mensaje SVM y regresión logística. Definir política híbrida con validación; fallback honesto.
- Integrar inferencia y análisis de mensajes, interfaz y tests de privacidad. Modelo host-only si se decide integrar ML en la extensión; de otro modo reglas host-only.
- Puerta: T03/T04/T05 y evaluación holdout cuando haya dataset, inferencia real y trazabilidad. Si faltan datos autorizados, continuar con smoke tests etiquetados y solicitar dataset; dejar validez externa pendiente. Evidencia: hashes, splits, matriz, model cards y export.

## Fase 3 — Extensión y laboratorio de navegación (RF04)
- Página neutra de riesgo y página legítima propias con contador/registro; no formularios de credenciales. Configurar service worker, popup, política, reglas declarativas previas limitadas a destinos locales, modo observación/prevención y exclusiones. Implementar warning local si viable, sin permisos globales. Analizar host solo mediante gesto/ámbito autorizado.
- Probar regla aplicada, ausencia de petición al destino de riesgo y acceso legítimo permitido, retirada de reglas, API caída. Automatizar Chromium cuando soporte extensiones; documentar instalación manual Chrome y Edge, resultados por versión y evidencia.
- Puerta: T06–T09/T18. Evidencia de bloqueo previo y acceso legítimo, no solo captura del popup. Fallos o pruebas manuales pendientes explícitos.

## Fase 4 — Portal IAM y passkeys (RF05/RF06)
- Crear portal ficticio, cuentas separadas A/B, contenido ficticio, sesiones opacas, RBAC, CSRF, rate limiting y revocación. Migraciones y fixtures sin secretos persistidos. Implementar WebAuthn con python-fido2, challenge server-side, verificación de origin/RP ID/UV/firma/asociación, enrolamiento autorizado y sin fallback para B.
- Probar flujo real con autenticador virtual Chromium y autenticador disponible. Pruebas negativas del verificador y, cuando viable, navegador en origen distinto de laboratorio. Simular exposición de contraseña con fixture preconocida del portal; ninguna captura. Documentar recuperación fuera de alcance y riesgos residuales.
- Puerta: T10–T14. Evidencia de login, passkey válido, rechazos, revocación y ausencia de fallback. Si no hay autenticador, marcar validación local pendiente.

## Fase 5 — Dashboard y seguridad integral (RF07)
- Completar interfaz React: resumen, analizadores, incidentes, extensión, identidades, sesiones, experimentos y auditoría. Agregados desde BD, filtros, paginación, estados, export CSV/JSON, permisos y pruebas. No números simulados fuera de fixtures claramente marcadas.
- Revisar seguridad de dependencias, autorización por objeto, logs, sanitización, CSRF, cookies, CORS, límites, no egress, Compose loopback, estado degradado. Corregir hallazgos y volver a probar. Registrar limitaciones.
- Puerta: T14–T16 y regresiones. Evidencia de queries vs dashboard y pantallas reales.

## Fase 6 — Evaluación experimental (RF08)
- Fijar protocolo y umbrales antes de test. E1: holdout separado URL/mensaje, heurística/ML/híbrido. E2: misma navegación de prueba con y sin reglas; confirmar servidor y navegador. E3: mismo riesgo de contraseña preconocida en cuentas equivalentes, autenticación válida, revocación y rechazo de origen. Restablecer estado y registrar versiones, IDs, fechas, evidencia y limitaciones.
- Generar métricas y reportes desde CSV/JSON/BD, p50/p95, matrices, tasas, riesgo residual. Nunca combinar pruebas de clasificación y bloqueo como si fueran una misma métrica. Si no se puede ejecutar localmente, entregar instrucciones y plantillas vacías.
- Puerta: T17 y matriz de aceptación RF01–RF08. Evidencia: datos brutos redactados, reportes, capturas reales y resumen de resultados, no porcentajes inventados.

## Fase 7 — Documentación y entrega
- Revisar instalación desde un entorno limpio cuando sea viable, pruebas de regresión, README y manuales. Crear informe con los cinco puntos del profesor, matriz de trazabilidad y riesgos. Preparar diapositivas/guion de 8–10 minutos y ZIP sin secretos ni archivos no redistribuibles. Registrar qué pruebas se ejecutaron y cuáles no.
- Puerta final: todos los criterios verificados o declarados explícitamente pendientes; comparación inicial/final sustentada. No ocultar fallos. Verificar ZIP y archivos.

## Contrato de ejecución (Codex debe implementar y validar)
Proponer comandos equivalentes para el entorno real y anotarlos en README:
- `docker compose config` / `docker compose up -d --build` / `docker compose ps` / `docker compose down` (no borrar volúmenes por defecto).
- Migraciones Alembic y generación de fixtures de laboratorio con scripts documentados.
- `pytest` para backend y ML, ejecución independiente de tests sin red.
- `npm ci`, `npm run lint`, `npm run build` para frontend; Playwright con comandos de instalación y ejecución autorizados, sin depender de un navegador remoto.
- CLI de entrenamiento y evaluación con paths, semillas y config explícitos; no bajar datasets de forma silenciosa.
- Runner E1/E2/E3 con salida en `docs/evidence/` o ubicación documentada; scripts de métricas desde resultados.
- Instrucciones para instalar extensión unpacked por separado en Chrome y Edge y desinstalarla al finalizar la demostración.

## Plantilla PROJECT_STATUS.md (crear y mantener)
```
# Estado del proyecto
Última actualización UTC:
Fase activa:
Entorno y versiones verificadas:
| RF/AC | Estado | Archivos | Prueba | Evidencia | Pendiente |
Decisiones y cambios de alcance:
Problemas reales / mitigaciones:
Comandos ejecutados y resultados:
Siguiente paso concreto:
```
Estados: no iniciado, en progreso, implementado sin verificar, probado, fallido, pendiente local, no aplicable justificado. Nunca marcar probado sin evidencia.

## Plantilla de evidencia y bitácora
Por prueba: ID, RF, escenario, UTC, hardware/versiones, commit/config hash, precondición, comando/pasos, resultado esperado, resultado observado, duración, estado, archivo evidencia, limitación. Nombrar capturas `Txx_A_o_B_fecha.png`, guardar logs redactados, no fabricar capturas. Por problema: síntoma, reproducción, causa confirmada/hipótesis, solución aplicada, reprueba, estado. Mantener datos sin secretos. Matriz de trazabilidad: pregunta profesor -> requisito -> prueba -> evidencia -> sección informe.

## Guion de sustentación sugerido
1. Problema y riesgos (1 min). 2. Arquitectura y aporte propio (1 min). 3. URL/mensaje y explicación del modelo (2 min). 4. Observación vs prevención en página neutra local (2 min). 5. Contraseña ficticia preconocida vs passkey-only y revocación (2 min). 6. Métricas reales, fallos y medidas adicionales (2 min). Guardar resultados y una captura real previa como respaldo, no sustituir por datos inventados.

## Prompts para continuar por hitos
- "Lee AGENTS.md, REQUIREMENTS.md, PLAN.md y PROJECT_STATUS.md. Continúa la fase siguiente incompleta, implementa, prueba y actualiza evidencia y estado. No repitas trabajo validado."
- "Audita los criterios RF01–RF08 y RNF. Corrige defectos críticos, ejecuta regresiones y distingue pruebas pendientes locales. No amplíes alcance."
- "Con las evidencias reales de E1/E2/E3, genera informe, manuales, gráficas y guion. Si falta algún resultado, márcalo pendiente. Responde los cinco requisitos del profesor."
