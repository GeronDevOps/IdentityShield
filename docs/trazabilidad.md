# Trazabilidad y aceptación

| Exigencia del profesor | Requisitos | Pruebas / evidencia | Sección del informe |
|---|---|---|---|
| Describa paso a paso qué hizo, qué herramientas utilizó y qué configuraciones o procedimientos realizó. | RNF01, RNF06, RNF07 y RF01–RF08 | [README](../README.md), [arquitectura](architecture.md) y [manual](manual-tecnico.md) | Punto 1 del [informe](reports/informe-final.md) |
| Explique los problemas que surgieron y cómo los abordó. | RNF01–RNF07 | [Bitácora](bitacora.md) y [decisiones](decisiones.md) | Punto 2 del informe |
| Presente las evidencias, pruebas, capturas de pantalla o mediciones que permitan observar los resultados de la solución. | RF01–RF08 | [Índice de pruebas](evidence/index.md) y [regresión final](evidence/fase-7.md) | Punto 3 del informe |
| Compare la situación inicial con los resultados finales e indique si el problema fue solucionado total o parcialmente, o si se logró reducir el riesgo. | RF08 y RNF05 | [Evidencia de T17](evidence/fase-6.md) y [protocolo](protocolo-experimental.md) | Punto 4 del informe |
| Explique qué medidas adicionales deberían implementarse. | Riesgo residual | [Matriz de riesgos](riesgos.md) y [alcance experimental](evidence/fase-6.md) | Punto 5 del informe |

## Criterios funcionales

| Criterio | Pruebas y evidencia | Estado de aceptación |
|---|---|---|
| RF01 / AC01 | T01, T02 y T15. [URLs y persistencia](evidence/fases-0-1.md) | Probado en laboratorio. |
| RF02 / AC02 | T03, T04 y E1. [Partición, modelos y métricas](evidence/fase-2.md) | Probado con fixtures. Pendientes corpora externos de URL y mensaje. |
| RF03 / AC03 | T05. [Análisis y redacción de mensajes](evidence/fase-2.md) | Probado en laboratorio. La eficacia externa del clasificador pertenece a E1. |
| RF04 / AC04 | T06–T09 y E2. [Navegador y contador](evidence/fase-3.md) | Probado con Chromium de Playwright. T18 pendiente en Chrome y Edge comerciales. |
| RF05 / AC05 | T10, T13, T14 y E3. [Cuentas y sesiones](evidence/fase-4.md) | Probado en laboratorio con cuentas ficticias. |
| RF06 / AC06 | T11, T12 y E3. [Passkey y controles WebAuthn](evidence/fase-4.md) | Probado con CTAP2 virtual. Windows Hello o llave física pendientes. |
| RF07 / AC07 | T14–T16. [Dashboard, PostgreSQL y exportación](evidence/fase-5.md) | Probado con PostgreSQL nativo y Chromium. |
| RF08 / AC08 | T17. [Protocolo, archivos, cálculo y comparación](evidence/fase-6.md) | E2/E3 probados en laboratorio y E1 con fixtures. E1 externo pendiente. |

## Criterios no funcionales

| Criterio | Evidencia de cierre | Estado |
|---|---|---|
| RNF01 · instalación | [Reproducción limpia](evidence/fase-7.md), salud y persistencia T15 | Entorno nativo probado y Compose validado por configuración. Despliegue de Docker Engine/Nginx pendiente. |
| RNF02 · privacidad | T05, T14 y [verificación del ZIP](evidence/fase-7.md) | Redacción, límites y distribución verificados en el alcance de la entrega. |
| RNF03 · controles de aplicación | T14 y [validación de seguridad](evidence/fase-5.md) | Probado en el entorno local. |
| RNF04 · disponibilidad | T09 y T15. [Estado degradado y reinicio](evidence/fase-5.md) | Probado en el entorno local. |
| RNF05 · rendimiento | T17. [Latencias y recursos](evidence/fase-6-ensayo/metrics.json) | Medido para la carga de laboratorio registrada. |
| RNF06 · mantenibilidad | [Lint, compilación y pruebas](evidence/fase-7.md) | Pruebas y compilación verificadas. La información de cobertura se limita a mediciones documentadas. El directorio carecía de metadatos Git. |
| RNF07 · autorización | [Topología](architecture.md), T06–T09 y [protocolo](protocolo-experimental.md) | Ensayos en loopback con fixtures legítimas. Validación de la red en Docker pendiente. |
