# Diseño e implementación de un sistema integral de detección, prevención y mitigación de ataques de phishing y suplantación de identidad en plataformas digitales

**IdentityShield** · Trabajo final individual de Seguridad Informática  
Ingeniería de Sistemas · Universidad de Pamplona

## Resumen

IdentityShield integra análisis estático de URLs y mensajes, prevención en el navegador, autenticación mediante passkeys y un panel de evidencia. El analizador produce razones y una recomendación. La extensión aplica una regla previa sobre rutas neutras. El portal protege una cuenta ficticia mediante WebAuthn y puede invalidar su sesión. La evaluación local verificó esas funciones con PostgreSQL y Chromium. Quedan pendientes la validación externa de clasificación, las pruebas manuales en navegadores comerciales, el autenticador físico y el despliegue con Docker Engine.

## Describa paso a paso qué hizo, qué herramientas utilizó y qué configuraciones o procedimientos realizó.

1. **Definí el laboratorio y la línea base.** Separé el portal y el sitio neutro en orígenes de loopback. PostgreSQL usa roles de migración y ejecución. Los escenarios usan cuentas ficticias separadas y el sitio neutro lleva contadores por caso. [Arquitectura y secuencia](../architecture.md) · [Modelo de amenazas](../threat-model.md).
2. **Implementé la detección explicable.** FastAPI valida la cadena, aplica reglas versionadas y registra una proyección redactada. El analizador de mensajes incorpora señales de presión temporal y solicitudes de credenciales, analiza URLs embebidas como cadenas y conserva una decisión por mensaje. El panel React muestra el riesgo, las razones y la versión. [Manual técnico](../manual-tecnico.md) · [Manual de usuario](../manual-usuario.md).
3. **Entrené y comparé modelos locales.** Python 3.12, pandas y scikit-learn separan grupos antes de ajustar TF-IDF y clasificadores. Para URL se compararon regresión logística, SVM lineal y Random Forest. Para texto se compararon regresión logística y SVM lineal. Los umbrales se eligieron con validación y la tarjeta conserva la opción seleccionada y sus hashes. E1 comparó heurística, ML e híbrido sobre el mismo holdout congelado de cada tarea. [ML](../ml.md) · [Procedencia de los datos](../../ml/datasets/README.md).
4. **Separé observación y prevención.** La extensión Manifest V3 consulta una política limitada a loopback. En prevención instala una regla declarativa antes de la navegación. La verificación cruza la página mostrada por Chromium y el contador independiente del sitio neutro. Se probó que una regla válida se conserva durante una caída de la API. [Extensión](../extension.md).
5. **Construí el portal y el catálogo de evidencia.** A usa contraseña protegida con Argon2id. B exige una passkey y su servidor valida el origen, la parte de confianza, el reto y la firma. Las sesiones son opacas y admiten caducidad y revocación. El panel restringe consultas y exportaciones por rol y registra las corridas en PostgreSQL. [IAM](../portal-iam.md) · [Modelo de datos](../database.md) · [Dashboard](../dashboard.md).
6. **Definí y ejecuté la evaluación.** El runner fija casos, orden, versiones y umbrales. Los registros redactados permiten regenerar CSV, métricas e informe. La distribución de código, documentación y evidencia tiene verificación SHA-256 por archivo. [Protocolo](../protocolo-experimental.md) · [Evaluación](../evaluacion.md) · [Entrega](../entrega.md).

## Explique los problemas que surgieron y cómo los abordó.

| Problema observado | Corrección y comprobación |
|---|---|
| El directorio de trabajo carecía de metadatos Git y el equipo no disponía de Docker Engine. | Se documentó el límite de procedencia. Se usaron PostgreSQL portable con roles reales, Uvicorn, Vite y Chromium para comprobar persistencia, migración y navegador. La configuración de Compose se validó por separado. |
| Un conteo de importación devolvía −1 por inserción y el panel móvil ocupaba 621 px en un viewport de 390 px. | La importación pasó a contar filas devueltas por PostgreSQL. Se acotaron los mínimos de la cuadrícula y la repetición en Chromium midió 390 px de documento. |
| En E2, Playwright no devolvió estado HTTP al abrir la advertencia interna. | Se conservó la ausencia como dato. La confirmación exige advertencia visible y cero solicitudes al destino. La repetición arrojó 10 confirmaciones en prevención. |
| La toma de recursos seguía al lanzador de Python y una aserción de E3 confundía dos avisos simultáneos. | Se corrigió el muestreo al PID del trabajador Uvicorn y se limitó la aserción al mensaje de revocación. La repetición completó el benchmark y el recorrido de identidad. |
| Solo se dispuso de datos sintéticos revisados. | E1 externo quedó N/D. El procedimiento para corpus autorizados exige licencia, procedencia, grupos y revisión de privacidad. |

[Bitácora y repruebas](../bitacora.md) · [Decisiones técnicas](../decisiones.md).

## Presente las evidencias, pruebas, capturas de pantalla o mediciones que permitan observar los resultados de la solución.

| Componente | Evidencia observada |
|---|---|
| E1 URL | Cuatro muestras sintéticas por variante. Heurística, ML e híbrido produjeron 2 VP y 2 VN cada uno. |
| E1 mensaje | Cuatro muestras sintéticas por variante. ML produjo 2 VP y 2 VN. Heurística e híbrido produjeron 2 FN y 2 VN. La política operativa mantiene la decisión heurística cuando el modelo se entrenó con fixtures. |
| E2 prevención | 40 navegaciones. Bajo observación, 0/10 bloqueos de riesgo. Bajo prevención, 10/10 bloqueos confirmados. La ruta legítima llegó al servidor en 10/10 intentos de cada modo. |
| E3 identidad | La contraseña ficticia concedió acceso a A en 3/3 intentos y a B en 0/3. B inició sesión con passkey en 3/3. Chromium rechazó el origen neutro en 3/3 y el recurso protegido respondió HTTP 401 en 3/3 consultas tras revocación. |
| Rendimiento local | 100 análisis secuenciales exitosos tras cinco calentamientos. Cliente p50 de 22,036 ms y p95 de 28,258 ms. Motor p95 de 3,414 ms. Las mediciones corresponden a esa configuración y carga. |
| Persistencia y entrega | T17 registró 79 observaciones en PostgreSQL. Las métricas, el informe experimental y cuatro CSV se regeneraron byte por byte. El registro de cierre documenta las pruebas sobre una extracción limpia. |

[Matrices y resultados E1–E3](../evidence/fase-6-ensayo/report.md) · [Evidencia de fase 6](../evidence/fase-6.md) · [Advertencia de laboratorio](../evidence/fase-6-ensayo/T17_B_E2_2026-12-05.png) · [Revocación observada](../evidence/fase-6-ensayo/T17_B_E3_revocada_2026-12-05.png) · [Regresión de entrega](../evidence/fase-7.md).

## Compare la situación inicial con los resultados finales e indique si el problema fue solucionado total o parcialmente, o si se logró reducir el riesgo.

El problema se aborda **parcialmente** en las condiciones medidas. En E2, la regla previa cambió la proporción de bloqueos de la ruta de riesgo de 0/10 a 10/10, una diferencia observada de 100 puntos porcentuales. El recorrido legítimo se mantuvo en 10/10 en ambos modos. La prueba concentra sus repeticiones en las mismas dos rutas y el mismo equipo.

En E3, el escenario con contraseña concedió 3/3 accesos con la fixture preconocida. El escenario protegido por passkey concedió 0/3 accesos por ese método y conservó 3/3 accesos legítimos con passkey. La revocación impidió seguir consultando el recurso protegido en los tres casos. El cambio observado corresponde a una pareja ficticia y un autenticador virtual. Destinos nuevos, dispositivos comprometidos, sesiones válidas robadas y mecanismos de recuperación débiles siguen siendo riesgos relevantes.

E1 demuestra que las tres variantes pueden evaluarse con una partición congelada, registros por muestra y denominadores explícitos. Las cuatro muestras por tarea son sintéticas. La eficacia y la tasa de falsos positivos en datos independientes quedan N/D. Las estimaciones cualitativas de probabilidad e impacto de la matriz de riesgos se mantienen separadas de las tasas observadas. [Riesgos y supuestos](../riesgos.md) · [Matriz de aceptación](../trazabilidad.md).

## Explique qué medidas adicionales deberían implementarse.

| Prioridad propuesta | Medida y motivo |
|---|---|
| 1 | Obtener corpus etiquetados y autorizados por idioma y fuente. Congelar la partición y repetir E1. Revisar falsos positivos, cobertura y deriva antes de actualizar modelos. Añadir reputación mediante fuentes aprobadas y con un alcance de privacidad explícito. |
| 2 | Validar Chrome, Edge y un autenticador físico. Para un uso fuera de loopback, diseñar HTTPS confiable, recuperación reforzada, gestión de llaves y revocación ante pérdida de dispositivo. |
| 3 | Reproducir Compose y verificar redes privadas, retención, restauración y auditoría con operadores separados. Diseñar alertas de abuso de sesión y medidas de protección de dispositivos. |
| 4 | Combinar SPF, DKIM y DMARC con capacitación para reconocer solicitudes inesperadas y canales de reporte. Estas medidas corresponden a una implantación futura. |

[Pendientes de aceptación y reproducción](../entrega.md).
