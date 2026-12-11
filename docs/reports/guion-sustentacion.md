# Guion de sustentación de IdentityShield

Duración estimada **9 min 20 s**. Prepara el laboratorio disponible y abre el informe experimental y las capturas de respaldo antes de la exposición. Usa cuentas ficticias. Mantén fuera de pantalla la contraseña, el código de enrolamiento y el token de la extensión.

| Tiempo | Qué mostrar | Mensaje |
|---|---|---|
| 0:00–0:50 | Título y [matriz de riesgos](../riesgos.md) | «Un enlace puede inducir una decisión equivocada y una contraseña expuesta puede abrir una cuenta. Medí tres controles para analizar una entrada, prevenir una navegación y autenticar una identidad». |
| 0:50–1:55 | [Arquitectura](../architecture.md) y [base de datos](../database.md) | Señala el navegador, el backend modular y PostgreSQL. Explica los orígenes de loopback, los roles y la redacción. Presenta el aporte de medir por separado detección, prevención y acceso. |
| 1:55–3:30 | Dashboard y analizadores | Introduce una cadena de dominio .example como texto en el analizador. Enseña una razón, el alcance y la versión. Usa un mensaje ficticio para mostrar la redacción. Explica la partición por grupos y las abstenciones. [Captura de respaldo](../evidence/fase-5-dashboard/T16_A_resumen_2026-12-05.png). |
| 3:30–5:15 | Extensión, ruta neutra y contador | Muestra observación y prevención en el perfil de laboratorio. «El navegador mostró la advertencia y al servidor de destino no llegó la solicitud». Enseña el control legítimo y explica que la regla se instaló antes de navegar. [Observación](../evidence/fase-6-ensayo/T17_A_E2_2026-12-05.png) · [advertencia](../evidence/fase-6-ensayo/T17_B_E2_2026-12-05.png). |
| 5:15–7:00 | Portal, perfil B y revocación | «La misma contraseña de fixture concedió tres accesos a A y cero a B. B completó tres accesos con passkey virtual. Tras la revocación, el recurso protegido respondió HTTP 401». [B autenticada](../evidence/fase-6-ensayo/T17_B_E3_passkey_2026-12-05.png) · [revocación](../evidence/fase-6-ensayo/T17_B_E3_revocada_2026-12-05.png). |
| 7:00–8:55 | [Informe experimental](../evidence/fase-6-ensayo/report.md) y [matriz](../trazabilidad.md) | Presenta los denominadores. E2 pasó de 0/10 a 10/10 en la ruta de riesgo y conservó 10/10 accesos legítimos en cada modo. E1 usa cuatro muestras sintéticas por tarea. El p95 del cliente fue 28,258 ms con 100 solicitudes locales. Describe una corrección verificada y los pendientes de evaluación externa, Chrome/Edge, autenticador físico y Docker Engine. |
| 8:55–9:20 | [Comparación y medidas propuestas](informe-final.md) | «La reducción observada corresponde al laboratorio». Prioriza corpus autorizado, HTTPS, recuperación de credenciales y protección de dispositivos. |

## Antes de exponer

- Abre el [índice de evidencias](../evidence/index.md) y la [guía de entrega](../entrega.md). Ten a mano el JSON del servidor, las capturas y el cuadro experimental.
- Si una demostración en directo se interrumpe, muestra la captura y el registro y preséntalos como evidencia de una corrida anterior. La duración del guion es estimada.
