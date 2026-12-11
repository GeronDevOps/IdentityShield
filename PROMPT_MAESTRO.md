# Prompt maestro — IdentityShield (enviar a Codex)

Actúa como arquitecto de software, ingeniero de ciberseguridad defensiva, especialista en IAM/WebAuthn, ingeniero de machine learning, desarrollador full stack y responsable de QA/DevSecOps. Desarrolla **IdentityShield – Anti-Phishing & Identity Protection System** como proyecto final individual de Seguridad Informática de Ingeniería de Sistemas, Universidad de Pamplona.

Tema asignado: suplantación de identidad mediante phishing y robo de credenciales en plataformas digitales. Título: Diseño e implementación de un sistema integral de detección, prevención y mitigación de ataques de phishing y suplantación de identidad en plataformas digitales.

Lee íntegramente `AGENTS.md`, `REQUIREMENTS.md` y `PLAN.md` del repositorio actual. Estos documentos son parte del encargo. Implementa los ocho módulos obligatorios y sus criterios de aceptación: motor de URLs, machine learning, análisis de mensajes, extensión Chrome/Edge, plataforma empresarial de laboratorio, passkeys, dashboard y evaluación experimental. No amplíes alcance a OCR, QR, SIEM, integración de correo real o inteligencia de amenazas externa sin autorización.

Necesito código real, no una interfaz con datos aleatorios ni un documento de diseño como sustituto de implementación. La plataforma debe poder analizar texto y URLs sin abrirlos, explicar indicadores, prevenir navegación a destinos de prueba preconfigurados, autenticar con WebAuthn en el portal propio, revocar sesiones de laboratorio y medir su efectividad. Debe funcionar sin servicios pagos ni claves de APIs externas. Todos los tests defensivos deben limitarse a un entorno local con datos ficticios; no crear páginas de captura de credenciales, copiar marcas, enviar campañas ni acceder a destinos externos sospechosos. El sitio de riesgo será una página neutra sin formulario.

### Primera ejecución
1. Inspecciona el workspace, Git, herramientas, recursos disponibles y restricciones de ejecución. No modifiques el host sin autorización.
2. Lee y valida los contratos técnicos; verifica compatibilidad de dependencias en sus fuentes oficiales cuando tengas acceso. Registra versiones verificadas, fuentes y lo que no pudiste confirmar.
3. Crea `PROJECT_STATUS.md`, `docs/bitacora.md`, `docs/decisiones.md`, diagramas Mermaid, estructura de directorios y una matriz de trazabilidad inicial. No sobrescribas los documentos de especificación.
4. Ejecuta la fase 0 y luego la fase 1 de PLAN.md: una infraestructura local reproducible y una primera funcionalidad vertical que analice una URL de forma estática, guarde su decisión real y muestre el resultado mediante el frontend básico.
5. Ejecuta pruebas posibles, corrige errores, registra resultados reales y deja instrucciones exactas para comprobar en mi equipo aquello que no puedas ejecutar.
6. Entrega un resumen breve: archivos, comandos, resultados, bloqueos, criterios satisfechos y siguiente fase. Mantén el plan actualizado. No declares terminada una funcionalidad sin evidencia.

En las siguientes tareas continúa desde el estado registrado, sin empezar de cero. Prioriza los ocho módulos y sus criterios obligatorios sobre refinamientos opcionales. Mantén el código y la documentación comprensibles para un estudiante que deberá sustentarlos. Respeta el alcance y los límites de AGENTS.md.

### Entrega final
Código, configuraciones, dependencias bloqueadas, scripts, migraciones, modelos entrenables, manifiesto MV3, pruebas, dataset documentado (o instrucciones de adquisición si no se puede redistribuir), evidencia real, matriz de riesgos y trazabilidad, comparación inicial/final, manual técnico y de usuario, informe académico y guion de sustentación. No rellenes resultados ausentes: márcalos pendientes o N/D. El informe debe responder las cinco preguntas del profesor indicadas en REQUIREMENTS.md.
