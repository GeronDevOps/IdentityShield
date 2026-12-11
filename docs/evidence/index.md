# Índice de evidencia

| ID | Requisito | Escenario | Estado | Evidencia |
|---|---|---|---|---|
| F0 | RNF01/RNF07 | Inventario y topología | PASS para configuración, pendiente ejecución con Docker Engine | [Bitácora](../bitacora.md), [pruebas del hito](fases-0-1.md) |
| T01/T02 | RF01 | Parsing, IDNA, reglas y ausencia de egress | PASS | [Pruebas del hito](fases-0-1.md) |
| T14 | RNF02/RNF03 | Validación, salida textual, RBAC, CSRF y límites | PASS en fase 1 | [Pruebas del hito](fases-0-1.md) |
| T15 | RF01 y RNF01 | Migración, persistencia y reinicio | PASS con PostgreSQL nativo | [Pruebas del hito](fases-0-1.md), [captura real](T15_URL_2026-12-04.png) |
| RF07 base | RF07 | Navegador, análisis, historial tras recarga y cierre de sesión | PASS con Chromium | [Captura real](T15_URL_2026-12-04.png) |
| T03 | RF02 | Dedupe, agrupación y ajuste de TF-IDF solo con entrenamiento | PASS con fixtures | [Evidencia fase 2](fase-2.md) |
| T04 | RF02 | Holdout por grupo, inferencia y heurística sin modelo | PASS con fixtures, evaluación externa pendiente | [URLs](fase-2-ml/url/metrics.csv) · [mensajes](fase-2-ml/message/metrics.csv) · [evidencia fase 2](fase-2.md) |
| T05 | RF03 | Señales, redacción, límites, URLs embebidas e historial | PASS con PostgreSQL nativo y Chromium | [Captura con ML de prueba](fase-2-ml/T05_ML_2026-12-04.png) · [captura sin modelo](fase-2-ml/T05_Fallback_2026-12-04.png) · [evidencia fase 2](fase-2.md) |
| T06 | RF04 | Observación, análisis manual y llegada al destino | PASS en Chromium | [Evidencia fase 3](fase-3.md) |
| T07 | RF04 | Regla preinstalada, advertencia y contador neutro sin incremento | PASS en Chromium | [Captura](fase-3-mv3/T07_B_2026-12-04.png) · [contadores](fase-3-mv3/T06-T09_Chromium_2026-12-04.json) |
| T08 | RF04 | Control legítimo, prefijo vecino, exclusiones y retirada | PASS en Chromium | [Evidencia fase 3](fase-3.md) |
| T09 | RF04 | Caída real de API, degradación y regla previa | PASS en Chromium | [Captura](fase-3-mv3/T09_B_2026-12-04.png) · [contadores](fase-3-mv3/T06-T09_Chromium_2026-12-04.json) |
| T10 | RF05 | Contraseña ficticia en A y B | PASS en Chromium y PostgreSQL | [Evidencia fase 4](fase-4.md) |
| T11 | RF06 | Enrolamiento y acceso por passkey | PASS con CTAP2 virtual, pendiente autenticador físico | [Captura](fase-4-iam/T11_B_2026-12-04.png) · [evidencia fase 4](fase-4.md) |
| T12 | RF06 | Origen, reto, firma, cuenta, caducidad y consumo | PASS en el laboratorio | [Evidencia fase 4](fase-4.md) |
| T13 | RF05/RF06 | Rotación, revocación y expiración de sesiones | PASS en Chromium y PostgreSQL | [Evidencia fase 4](fase-4.md) |
| T14 fase 4 | RNF02/RNF03 | Roles, CSRF, tasa y persistencia mínima | PASS con PostgreSQL nativo | [Evidencia fase 4](fase-4.md) |
| T14 fase 5 | RF07/RNF02/RNF03 | Autorización, origen, CSP, redacción, fórmulas y permisos de base | PASS con Chromium y PostgreSQL nativo | [Evidencia fase 5](fase-5.md) |
| T15 fase 5 | RF07/RNF04 | Migración desde 0004, caída real de base y recuperación | PASS con Chromium y PostgreSQL nativo | [Captura degradada](fase-5-dashboard/T15_B_degradado_2026-12-05.png) · [verificación](fase-5-dashboard/T14-T16_Chromium_PG_2026-12-05.json) |
| T16 | RF07 | Dashboard, consultas SQL equivalentes, filtros, exportaciones y adaptación móvil | PASS con Chromium y PostgreSQL nativo | [Resumen](fase-5-dashboard/T16_A_resumen_2026-12-05.png) · [CSV](fase-5-dashboard/T16_metricas_2026-12-05.csv) · [evidencia fase 5](fase-5.md) |
| T17 | RF08 / RNF05 | Holdout de fixture, navegación A/B, identidad A/B, latencia y registro SQL | PASS local, pendiente E1 externo | [Matriz y comandos](fase-6.md) · [informe generado](fase-6-ensayo/report.md) · [métricas](fase-6-ensayo/metrics.json) |
| T18 | RF04 | Instalación unpacked manual en Chrome y Edge comerciales | Pendiente local | [Procedimiento por navegador](../extension.md#instalar-manualmente-en-chrome-y-edge-t18) |
| Cierre | RNF01, RNF02, RNF06 y RF07/RF08 | Instalación limpia, regresión, informe, guion e integridad del archivo de entrega | PASS en el entorno nativo. Pendientes de aceptación documentados | [Resultados de fase 7](fase-7.md) · [recuperación de PostgreSQL](fase-7-dashboard.json) |
| Operación Windows | RNF01/RNF07, RF01–RF08 | Arranque persistente, migración, inferencia fixture, portal, API de extensión, catálogo y aislamiento | PASS nativo en loopback. Compose validado estáticamente. | [Comandos y resultados](devops-windows.md) · [HTTP/SQL](devops-windows-live.json) · [sockets](devops-windows-listeners.json) |

Última corrida de aceptación registrada en UTC: 2026-12-05. T17 conserva el alcance local y los pendientes de evaluación externa.
