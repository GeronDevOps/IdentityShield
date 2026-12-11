# Estado del proyecto

Última actualización UTC: 2026-12-05.

Fases 0 y 1 entregadas. Fase 2 verificada con fixtures. Fase 3 implementada con T06–T09 probados. Fase 4 verificada con PostgreSQL nativo y WebAuthn virtual. Fase 5 verificada con T14–T16. Fase 6 implementada y probada con T17 en el laboratorio. Fase 7 cerrada para la entrega documental y técnica verificada en Windows. La aceptación integral del producto queda parcial por E1 externo, T18 en Chrome y Edge, autenticador físico y despliegue con Docker Engine.

Operación Windows probada por PostgreSQL nativo persistente, Alembic, Uvicorn, Vite Preview y servidor neutro. Se crearon las cuentas ficticias `admin_lab`, `cuenta_a` y `cuenta_b`, se entrenaron y cargaron los dos modelos fixture y se incorporaron 79 observaciones redactadas al catálogo. B queda disponible para enrolar su primera passkey física. [Instalación y demostración](README.md#arranque-persistente-en-windows) · [pruebas operativas](docs/evidence/devops-windows.md).

Al cierre quedaron activos los cuatro servicios en loopback. El reinicio conservó los datos y repetir el arranque mantuvo los mismos procesos. Se verificaron 102 pruebas de backend, 12 de ML y empaquetado, 2 del sitio neutro, 5 de extensión y 7 casos de Chromium. [Evidencia tras reinicio](docs/evidence/devops-windows-restart.json).

| RF/AC | Estado | Archivos y prueba | Pendiente |
|---|---|---|---|
| RNF01 | Probado desde extracción limpia en Windows con ejecución nativa y configuración estática de Compose | `compose.yaml`, lockfiles, migración y T15. [Regresión de cierre](docs/evidence/fase-7.md) | Construir imágenes y ejecutar Nginx, redes, montajes y healthchecks con Docker Engine |
| RNF07 | Probado en fases 1–3 con verificación nativa | Motor sin conexiones al destino, navegador en loopback, configuración privada, sitio neutro y permisos acotados | Verificación del despliegue Docker |
| RF01 / AC01 | Probado | `backend/app/detection/` y `backend/app/services/url_analysis.py`. T01/T02/T15 | Evaluación científica externa en AC02/AC08 |
| RNF02/RNF03/RNF04 | Controles de fase 5 probados en laboratorio nativo | T14 y T15, RBAC, CSRF, redacción, pruebas CSV, permisos DB, CSP y caída/reinicio de PostgreSQL. Retención probada en una transacción revertida | Despliegue en Docker Engine y Nginx |
| RF07 / AC07 | Implementado y probado | T16 contrastó Chromium y CSV con SQL. T17 cargó 79 observaciones E1–E3 en el catálogo temporal. [Evidencia](docs/evidence/fase-5.md) | Reproducción de Docker/Nginx |
| RF02 / AC02 | Implementado y probado con fixtures | `ml/src/`, `backend/app/detection/models.py`, T03/T04, tarjetas y exportaciones por tarea | CSV externos autorizados para URL y mensajes, con licencia, procedencia y revisión sin datos personales |
| RF03 / AC03 | Probado en el laboratorio | `backend/app/services/message_analysis.py`, T05, PostgreSQL y Chromium | Evaluación científica del clasificador textual en AC02 |
| RF04 / AC04 | Implementado. T06–T09 probados | `extension/`, `lab/neutral-site/`, migración `0003_extension_lab` y runner Chromium | T18 manual en Chrome y Edge |
| RF05 / AC05 | Implementado y probado en laboratorio | Portal de Lumenvalle, cuentas A/B, revocación, T10, T13, T14 y E3 | Alcance de laboratorio |
| RF06 / AC06 | Implementado y probado con CTAP2 virtual | python-fido2, reto atómico en PostgreSQL, T11 y T12 | Validación con Windows Hello o llave física |
| RF08 / AC08 | Implementado y probado en laboratorio | E1 fixture, E2/E3 en Chromium, cálculo y reproducción de CSV/JSON y persistencia T17. [Evidencia](docs/evidence/fase-6.md) | E1 URL y mensajes con corpus externo autorizado |
| RNF05 | Probado en laboratorio | 100 análisis secuenciales con p95 de cliente de 28,258 ms, latencia pareada de navegación y medición de CPU/RAM del trabajador API. [Mediciones](docs/evidence/fase-6-ensayo/metrics.json) | Reproducción en el despliegue final |
| RNF06 | Pruebas y compilación verificadas | Regresión limpia, lint y trazado selectivo. [Cobertura informativa](docs/evidence/fase-7.md#cobertura-informativa) | Medición de cobertura de integración WebAuthn y trazabilidad por commit cuando se inicialice Git |

Entorno verificado: Windows NT 10.0.26200, 12 procesadores lógicos, Python 3.12.16 portable, Node 24.22.1, PostgreSQL 17.12 portable, Chromium 159.0.8154.6 y CLI Compose v5.8.1. El directorio carece de metadatos Git y el motor Docker no está disponible.

Decisiones: prueba nativa de PostgreSQL con roles reales, redacción a nivel de origen, política heurística versionada y dashboard bajo autenticación administrativa. Telemetría FastAPI desactivada. El cálculo de detección y la prevención de navegación mantienen criterios de evidencia distintos.

Resultados de fase 2: se ejecutaron los dos entrenamientos y 69 pruebas de ML y unidades. Pasaron 77 pruebas de backend y dos casos en Chromium tanto con modelos de prueba como con heurística sola. Se comprobó la migración de registros previos, la redacción del mensaje y la persistencia de los análisis, eventos y versiones de modelo tras reiniciar la base. La validación estática de Compose, el lint y la compilación también pasaron. [Evidencia fase 2](docs/evidence/fase-2.md) · [histórico fases 0–1](docs/evidence/fases-0-1.md).

Resultados de fase 3: pasaron 80 pruebas de backend, cinco de extensión, dos del sitio neutro y un recorrido integral en Chromium. La evidencia confirmó en dos intentos que la página de advertencia apareció y el contador de solicitudes al destino permaneció igual, incluido un intento con la API detenida. [Evidencia de fase 3](docs/evidence/fase-3.md).

Resultados de fase 4: pasaron 87 pruebas de backend y tres de Chromium, incluida la regresión del panel. A aceptó la contraseña ficticia y B rechazó ese mismo valor. B se enroló y autenticó con una passkey virtual. Se comprobaron los rechazos de WebAuthn y el acceso denegado tras revocación. [Evidencia de fase 4](docs/evidence/fase-4.md) · [manual del portal](docs/portal-iam.md).

Resultados de fase 5: aprobaron 99 pruebas de backend y cinco casos de Chromium entre la aceptación y las regresiones de análisis, IAM y MV3. La consulta SQL y la descarga coincidieron con las cinco tarjetas. La API siguió activa durante una detención de PostgreSQL y el panel recuperó sus registros al reiniciar. Se corrigieron el conteo de la importación y el ancho móvil. La auditoría de versiones fijadas obtuvo cero avisos en las fuentes consultadas. [Comandos y evidencias de fase 5](docs/evidence/fase-5.md) · [manual del dashboard](docs/dashboard.md).

Resultados de fase 6: aprobaron 102 pruebas de backend y dos casos de Chromium. En E2, la prevención bloqueó 10/10 navegaciones de riesgo y permitió la ruta legítima. En E3, la contraseña ficticia abrió A en 3/3 intentos y B en 0/3. B completó los tres accesos con passkey virtual y las tres pruebas de origen y revocación. E1 ejecutó tres variantes sobre cuatro muestras sintéticas por tarea. [Matriz y archivos de fase 6](docs/evidence/fase-6.md).

Fase 7: instalación limpia desde lockfiles, reproducción de 24 decisiones E1, suites de 102 pruebas backend y tres casos de navegador para T14–T17. Se prepararon el informe con las cinco exigencias docentes, la matriz de trazabilidad y el guion de 9 min 20 s estimados. [Entrega](docs/entrega.md) · [Pruebas](docs/evidence/fase-7.md).

El PLAN queda ejecutado en el alcance de laboratorio. Los recursos y procedimientos para cerrar las verificaciones pendientes están en la [guía de entrega](docs/entrega.md#aceptación-pendiente).

Consultar la [bitácora](docs/bitacora.md), las [decisiones](docs/decisiones.md) y el [índice de evidencia](docs/evidence/index.md).
