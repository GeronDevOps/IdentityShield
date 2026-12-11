# REQUIREMENTS.md — IdentityShield v1.0

## 1. Contexto y objetivos
Universidad de Pamplona · Ingeniería de Sistemas · Seguridad Informática · proyecto final individual.
Tema asignado: Suplantación de identidad mediante phishing y robo de credenciales en plataformas digitales.
Título: Diseño e implementación de un sistema integral de detección, prevención y mitigación de ataques de phishing y suplantación de identidad en plataformas digitales.

Problema: usuarios reciben mensajes y enlaces que pueden inducirlos a entregar credenciales. Una organización con autenticación basada solo en contraseña y sin análisis preventivo puede sufrir accesos no autorizados incluso si almacena contraseñas con hash seguro. La falta de registros dificulta investigar incidentes. El proyecto evalúa controles complementarios, no presupone que toda organización presente estas deficiencias.

Objetivo general: desarrollar y evaluar un sistema defensivo que analice indicadores de phishing, prevenga navegación a destinos de riesgo de laboratorio, reduzca la exposición de la identidad con passkeys y registre evidencias medibles.

Objetivos específicos: (1) diseñar laboratorio y línea base; (2) implementar análisis estático de URLs y mensajes; (3) entrenar y comparar clasificadores; (4) integrar extensión MV3; (5) implementar WebAuthn y gestión de sesiones; (6) visualizar eventos y decisiones; (7) evaluar detección, prevención, autenticación y disponibilidad; (8) documentar hallazgos, problemas y limitaciones.

## 2. Alcance, actores y límites
Actores: usuario de laboratorio (análisis y cuenta propia), administrador/analista (eventos, políticas, experimentos), sistema de pruebas (fixtures identificadas). Roles RBAC `user` y `admin`; la extensión usa un cliente de laboratorio con acceso únicamente a análisis/políticas necesarias, nunca a administración.

Ocho módulos obligatorios, RF01–RF08. Fuera de alcance: OCR/QR, cuentas externas, correo real, campañas, emulación de páginas de login engañosas, captura de contraseñas, visita activa a URLs maliciosas, interceptación de sesiones, fingerprinting, recolección de navegación personal, servicios pagos, publicación en tiendas, monitorización empresarial real. Todo en local, con consentimiento y datos ficticios. Véase AGENTS.md.

## 3. Arquitectura y tecnologías
Monolito modular FastAPI + worker/CLI de entrenamiento fuera del proceso web + SPA React + PostgreSQL + extensión MV3 independiente. Python 3.12, FastAPI, Uvicorn, Pydantic, SQLAlchemy 2, Alembic, psycopg, scikit-learn, pandas, numpy, python-fido2, Argon2id (argon2-cffi); React, TypeScript, Vite, Tailwind CSS, Recharts; JavaScript MV3; Pytest, Playwright y Docker Compose. Fijar versiones compatibles y lockfiles, verificar documentación oficial; no afirmar compatibilidad sin probar. Usar versiones LTS compatibles de Node y una versión mantenida de PostgreSQL. No se requiere GPU.

Topología propuesta (ajustar puertos libres y documentar):
- `http://localhost:8080`: frontend/portal empresarial ficticio y API bajo `/api/v1` por proxy de mismo origen. RP ID `localhost`, origin exacto `http://localhost:8080`. Verificar que navegador/entorno consideran loopback contexto seguro; si no, usar HTTPS local con autorización y origin configurado explícitamente. No deshabilitar comprobaciones.
- `http://127.0.0.1:8081`: página de riesgo neutral, marcada LABORATORIO, sin formularios, con contador de solicitudes verificable. Origen y host diferentes de localhost. Sin redirecciones a sitios reales.
- PostgreSQL y backend en red privada de Compose; publicar únicamente los puertos necesarios sobre `127.0.0.1` (validar resolución de localhost); sin publicación de BD. El frontend/proxy será la entrada normal. No exponer al LAN.
- Chrome/Edge: perfil de laboratorio, reglas limitadas al host/puerto/ruta de prueba y API local. Validar en ambos navegadores. Nada de permisos globales por defecto.
- Comparación A/B con configuración explícita de laboratorio y estado persistente separado o reiniciado reproduciblemente. No debilitar la seguridad de la propia administración.

```mermaid
flowchart LR
  U[Usuario de laboratorio] --> UI[Portal / dashboard]
  U --> EX[Extension MV3]
  EX -->|analisis minimo y politicas| API[FastAPI]
  UI --> API
  API --> HE[Motor heuristico]
  API --> ML[Clasificadores entrenados]
  API --> WA[WebAuthn y sesiones]
  HE --> R[Decision de riesgo]
  ML --> R
  R --> DB[(PostgreSQL)]
  WA --> DB
  EX -->|reglas previas verificadas| LAB[Pagina neutra local]
  DB --> EXP[Evaluacion experimental]
  TR[Entrenamiento offline] --> ML
```

Límites de confianza: texto/URL y eventos del cliente son no confiables; validar en API. Frontend y extensión no poseen secretos de servidor. DB privada; solo la API y scripts de migración autorizados acceden. Modelo cargado solo desde artefactos locales de entrenamiento confiable; verificar hash y metadatos. El portal y página neutra son orígenes distintos.

## 4. Requisitos funcionales

### RF01 — Motor estático de detección de URLs
- Entrada manual de cadena URL, HTTP/HTTPS únicamente; límites de longitud, parsing robusto, IDNA y normalización conservadora, sin resolución de red. Rechazar esquemas no soportados, caracteres de control y ambigüedades no manejadas. No decodificar repetidamente ni abrir enlaces.
- Extraer características léxicas: longitud de host/URL, subdominios, presencia de IP literal, caracteres no ASCII/punycode, separadores, información de usuario en autoridad, términos de autenticación y similitud con dominios de marcas **ficticias** protegidas. Usar lista de sufijos públicos local cuando se necesite dominio registrable, sin actualización de red implícita; documentar casos localhost/IP. HTTPS no implica legitimidad. Antigüedad/reputación/certificado quedan fuera del MVP por requerir datos externos.
- Motor heurístico versionado con reglas, pesos, razones, límites y umbrales configurables validados. Generar score 0–100 (no probabilidad), categoría bajo/medio/alto/indeterminado, acción recomendada permitir/advertir/bloquear según política, y explicación. No llamar seguro a un resultado bajo. Guardar versión, latencia y origen de análisis.
- URLs como texto no clicable; no guardar query/fragmento/userinfo ni credenciales; analizar manualmente en memoria y persistir versión redactada. Para extensión, utilizar host por defecto (y puerto/ruta fija del laboratorio si necesario); indicar modelo/alcance de entrada.
- AC01: pruebas de URLs válidas, inválidas, IDNA, dominios parecidos ficticios, IP literal, límites y esquemas; salida determinista y explicable; ausencia de conexiones a la URL; persistencia y manejo de error comprobados.

### RF02 — Clasificación mediante Machine Learning
- Dos tareas separadas: URL estática y mensaje textual. Para URL: comparar regresión logística sobre TF-IDF de caracteres, SVM lineal sobre TF-IDF de caracteres y Random Forest sobre características léxicas. Para mensajes: comparar regresión logística y SVM lineal con TF-IDF; Random Forest opcional si hay evidencia de valor. Usar pipelines de sklearn y semillas registradas.
- Preparar modelos de URL completa para análisis manual y, si se usa clasificación en extensión, modelo/evaluación independiente para host-only; no reutilizar sin validar las mismas características. Permitir heurística host-only si no hay modelo apto.
- CSV de entrada: `sample_id,text,label,group_id,source` y opcional `collected_at`, con label phishing/legitimate; URL y mensajes en datasets separados. Datos estáticos etiquetados con licencia/procedencia verificadas; no descargar páginas maliciosas. Candidatos: dataset académico de URLs con cadenas originales y licencia comprobada; corpus de mensajes etiquetado específicamente para phishing, no confundir spam con phishing. Si no hay corpus válido, utilizar fixtures únicamente para smoke tests, declarar evaluación externa pendiente y solicitar archivo autorizado. No incluir datos personales reales.
- Deduplicar exactos/canónicos, revisar conflictos de etiquetas; agrupar por dominio registrable/campaña o plantillas equivalentes; separación train/validation/test por grupo (orientativa 70/15/15 si viable), estratificación por grupos o CV agrupada. Ajustar vocabulario, escalado, hiperparámetros y umbral solo en entrenamiento/validación. No usar fuente, etiqueta, ID, nombre de fichero ni grupo como feature. Test final intacto; no seleccionar modelos usando test. Registrar recuentos, grupos, semilla, hashes, licencia y métricas. Documentar desbalance y sesgos de fuente/idioma.
- Guardar artefacto de entrenamiento confiable, `model_card.json`, versión de features, métricas, hash y dependencias. No deserializar archivos de usuarios. Si falta modelo mostrar indeterminado o heurística etiquetada; no inventar predicciones ML.
- Fusionar heurística y ML mediante política explícita, calibrada solo en validación si se expresa probabilidad. Márgenes SVM no son probabilidad. Mostrar desacuerdos y modelo usado; abstención cuando no hay datos suficientes. Documentar pesos y tradeoffs, no fijar un objetivo de exactitud como resultado garantizado.
- AC02: script reproducible de entrenamiento/evaluación, comparativa por modelo, matriz de confusión y métricas por dataset, tests sin fuga de grupos, inferencia consistente y fallback honesto. Resultado de dataset externo solo si existe evidencia; sin él, evaluación científica incompleta.

### RF03 — Análisis de mensajes sospechosos
- Interfaz para pegar SMS, correo o texto de mensajería ficticio; limitar tamaño, extraer URLs sin visitar, normalizar texto para NLP preservando semántica, detectar señales como solicitud de credenciales, presión temporal, amenazas y discrepancia de dominios. No enviar mensajes ni cargar adjuntos.
- Ejecutar clasificador textual si disponible y analizar cada URL extraída vía RF01. Agregar resultados con política documentada y razones; no duplicar conteos de un mensaje y sus URLs como incidentes independientes. Mostrar mensaje redactado o no persistir contenido; no almacenar texto bruto por defecto.
- AC03: mensaje legítimo, sospechoso sin URL, múltiples URLs, Unicode y entrada vacía/límite; resultados explicables y API sin acceso externo. Pruebas de privacidad y salida escapada.

### RF04 — Extensión Chrome y Edge
- Manifest V3, service worker, popup, página de advertencia propia, almacenamiento local y configuración de protección; permisos mínimos `storage`, `declarativeNetRequest` y acceso explícito al laboratorio cuando corresponda. `activeTab` solo para análisis bajo gesto del usuario si se usa. No pedir `<all_urls>` en MVP.
- Dos funciones diferenciadas: análisis manual de pestaña/host autorizado y aplicación de reglas dinámicas/estáticas preinstaladas para destinos neutros de laboratorio. Consultar API para puntuación y política, instalar reglas antes de navegación futura. `declarativeNetRequest` (main_frame) puede bloquear o redirigir a página interna de advertencia con recursos declarados según API. Anclar host/puerto/ruta para evitar coincidencias amplias. No afirmar que puede consultar API asincrónicamente y bloquear toda primera navegación. No inyectar scripts en formularios ni recopilar navegación personal.
- Modo observación: sin reglas de bloqueo, análisis/alerta identificado. Modo prevención: reglas locales aprobadas y verificadas, con lista de exclusión del portal/API. Popup muestra estado de sincronización y reglas. Fallo de API: mantener reglas ya válidas, mostrar estado degradado; no afirmar que analiza nuevas URLs. Retirar reglas de laboratorio al deshabilitar modo prevención. Nada de secretos incrustados; si se requiere token, emitido para cliente local de alcance mínimo y revocable.
- Evento de regla instalada != navegación bloqueada. Para evidencia medir ausencia de petición al servidor neutral y resultado del navegador por caso; si telemetría de la extensión no está disponible, registrar bloqueo confirmado desde el runner de pruebas. No falsear contador. Los navegadores pueden conservar estado: limpiar caché/estado de pruebas y usar identificadores de caso no sensibles.
- AC04: instalación unpacked manual en Chrome y Edge, observación y prevención comparables, navegación legítima permitida, destino neutral bloqueado antes de llegar al servidor por regla preinstalada, retirada de regla, exclusiones, API caída, permisos mínimos. Playwright Chromium automatiza cuando sea viable, pero no sustituye evidencia real de ambos navegadores. Documentar restricciones de extensiones y pruebas pendientes.

### RF05 — Plataforma empresarial de laboratorio
- Empresa ficticia con portal, perfil de usuario, contenido ficticio de bajo impacto, login, logout y roles. Contraseñas Argon2id, rate limit y respuestas genéricas; no crear un sistema deliberadamente inseguro.
- Escenario A: cuenta de prueba de contraseña tradicional y controles básicos constantes. Escenario B: cuenta passkey-only equivalente, sin fallback de contraseña. Usar fixtures de cuentas ficticias separadas o restablecer estado. Separar el login del portal del dashboard administrativo (mismo backend permitido, autorización obligatoria).
- Gestión de sesiones opacas: token aleatorio de alta entropía, hash en BD, expiración absoluta/inactividad, rotación al autenticar, revocación por usuario/admin autorizado; cookie HttpOnly, SameSite y Secure para HTTPS; excepción local explícita si HTTP loopback lo requiere, nunca producción. Protección CSRF para mutaciones, CORS mínimo. Auditar creación/revocación de sesión sin tokens.
- Simular exposición de una contraseña ficticia ya conocida por la fixture de prueba: verificar que una autenticación por contraseña funciona para cuenta A y no para B. No capturar credenciales, ni imitar página de acceso real. Mostrar que la revocación invalida la sesión de prueba y que usuarios no revocados siguen accediendo.
- AC05: login/logout, hash seguro, RBAC, rate limit, revocación efectiva, protección CSRF, prueba A/B reproducible. No usuarios reales ni credenciales en código/logs; generador local de fixtures y secretos.

### RF06 — Passkeys mediante WebAuthn
- Registro y autenticación reales con navigator.credentials.create/get y biblioteca python-fido2. Enrolar solo con sesión autorizada y reautenticación reciente o bootstrap local controlado; recuperación fuera de alcance y documentada, sin fallback débil. Permitir registrar passkey de respaldo si tiempo. Mantener gestión del administrador independiente del experimento.
- Challenge generado criptográficamente, estado server-side, TTL corto (p.ej. 120 s), un solo uso, ligado a operación, cuenta y sesión/flujo. Consumir de forma atómica; rechazar reuso, vencimiento, cambio de usuario. Verificar tipo, origin exacto, RP ID/RP ID hash, firma, user presence, user verification requerida y asociación de credential ID/usuario; gestionar contador conforme a biblioteca/especificación y señalar anomalías sin asumir que todo contador cero es ataque (passkeys sincronizadas).
- Guardar credential ID, clave pública COSE, contador y metadatos mínimos; no claves privadas, biometría, PIN ni challenges en logs. Validar origin por configuración fija, no por cabecera Host arbitraria. Manejar cancelación, incompatibilidad y ausencia de autenticador con mensajes honestos. Pruebas con autenticador virtual de Chromium y manual con Windows Hello o autenticador compatible si disponible.
- Verificar rechazo desde otro host/origen del laboratorio mediante página neutral de prueba técnica (sin formulario de credenciales), o pruebas negativas del verificador con fixtures controladas. Diferenciar rechazo del navegador y rechazo de servidor; no afirmar que ocurrió uno si se midió el otro.
- AC06: registro y login passkey válido, rechazo challenge alterado/reusado/vencido, origin incorrecto, credencial de otra cuenta y firma inválida, sin fallback para B; prueba real de navegador o pendiente documentada. Passkeys reducen phishing de autenticación, no eliminan compromiso de dispositivo/sesión o recuperación insegura.

### RF07 — Dashboard de seguridad
- SPA en español, estética SOC profesional oscura con navegación lateral, responsive, accesible, contraste, estados vacíos/cargando/error, sin datos aleatorios. Secciones: resumen, analizador URL, analizador mensaje, incidentes/alertas, protección extensión, identidades/sesiones, experimentos y auditoría (según rol).
- Tarjetas con análisis totales, riesgo alto, alertas, bloqueos confirmados y sesiones revocadas; gráficas temporales/categorías con filtros de fecha, fuente, severidad, modo y origen de datos. Distinguir predicción de phishing, bloqueo y evento de seguridad. Mostrar modelo, versión, razones, latencia, fuente y estado de evidencia. Usar paginación y polling moderado (p.ej. 5–10 s); WebSockets no obligatorio. Exportación CSV de métricas y resultados, escapando fórmulas de spreadsheet. No mostrar URLs activas ni datos sensibles.
- AC07: UI conectada a API y PostgreSQL, filtros y métricas contrastadas con queries y fixtures, estados sin datos y caída de servicio, permisos de roles y exportación real; capturas de navegador reales cuando disponible.

### RF08 — Evaluación experimental
- Implementar runner local de pruebas, manifiestos de casos etiquetados, registro A/B, exportación CSV/JSON y reporte reproducible. Ejecutar misma configuración salvo control evaluado, mismos casos, orden documentado, datos/estado reiniciados, versiones y hora UTC. No mezclar fixtures sintéticas con test independiente.
- Tres experimentos: E1 análisis estático de URLs/mensajes en holdout, comparar heurística sola, ML y combinación; E2 navegación a rutas legítimas/neutras del laboratorio, modo observación vs reglas preinstaladas de prevención; E3 acceso a cuentas ficticias, contraseña conocida predefinida vs passkey-only, autenticación legítima y revocación. E2 no usa páginas de phishing reales y E3 no captura contraseñas. Medir cobertura por separado; E1 no demuestra bloqueo real.
- AC08: protocolo, casos, resultados reales y evidencia vinculada, métricas reproducibles a partir de datos, comparación A/B y limitaciones; si falta ejecución local, marcar evaluación pendiente y no concluir éxito.

## 5. Contratos de API y datos
API REST `/api/v1`, JSON validado, OpenAPI, errores consistentes y autorización por endpoint. Propuesta inicial (ajustar y documentar):

| Método y ruta | Función / acceso |
|---|---|
| GET /health, /ready | Estado mínimo, sin secretos |
| POST /auth/login, /auth/logout | Portal; login de escenario A o administración autorizada |
| GET /auth/me | Cuenta actual |
| POST /auth/passkeys/register/options, /verify | Registro autorizado (rutas completas bajo register) |
| POST /auth/passkeys/login/options, /verify | Autenticación WebAuthn (rutas completas bajo login) |
| GET /sessions; DELETE /sessions/{id} | Sesiones propias o administración autorizada |
| POST /analysis/url; POST /analysis/message | Análisis autorizado, limitado por tamaño/tasa |
| GET /extension/policy; POST /extension/events | Política de laboratorio y eventos mínimos autenticados |
| GET /events; GET /events/{id} | Consulta paginada, admin o propios según rol |
| GET /dashboard/summary | Métricas agregadas autorizadas |
| GET /experiments; GET /experiments/{id}/results | Admin: resultados registrados |
| GET /experiments/{id}/export | CSV/JSON protegido |
| GET /audit | Admin: auditoría |

`AnalysisResult`: id UUID, timestamp UTC, kind, input_scope (full_url/host_only/message), redacted_input opcional, risk_score nullable, risk_level, verdict, reasons[], recommended_action, heuristic_version, model_version nullable, ml_label nullable, ml_score_type nullable, ml_score nullable, latency_ms, source, dataset_kind (manual/fixture/holdout/lab), evidence_status. No raw secrets. No URL abierta por backend.

`SecurityEvent`: UUID, correlation_id, timestamp, kind (analysis/alert/policy_installed/block_confirmed/auth_success/auth_denied/session_revoked), actor_id opcional, severity, source, result, evidence_ref opcional, metadata allowlisted. Validar que eventos reportados por extensión no se confundan con hechos confirmados por servidor/runner.

Modelo relacional mínimo:
- users: id, username único, password_hash nullable, auth_mode, role, active, created_at. Restricción passkey_only sin contraseña utilizable.
- sessions: id, user_id FK, token_hash único, created_at, last_seen_at, expires_at, revoked_at.
- passkey_credentials: id, user_id FK, credential_id único, public_key, sign_count, created_at, last_used_at.
- webauthn_challenges: id, user_id/flow_id, session_id opcional, operation, state protegido, expires_at, consumed_at.
- analyses: id, user_id nullable, kind, scope, redacted_input nullable, score, verdict, reasons JSON, versions, latency, timestamp, source.
- security_events: id, analysis_id nullable, actor_id nullable, correlation_id, kind, severity, result, evidence_ref, timestamp, metadata.
- policies: id, version única, mode, scope, thresholds, rules, enabled, created_by, created_at.
- model_versions: id, task, version, artifact_hash, feature_version, metadata, trained_at.
- experiment_runs: id, protocol_version, experiment, scenario, dataset_hash, configuration_hash, versions, started_at, finished_at, status.
- experiment_results: id, run_id FK, case_id, expected_label/action, actual_label/action, timestamps, outcome, evidence_ref; unique(run_id,case_id).
- audit_logs: id, actor_id, action, target_type, target_id, result, timestamp, metadata redactada.

UUIDs, FK, restricciones de valores/consistencia, índices por fecha/categoría/actor, migraciones y transacciones. Evitar cascadas que destruyan evidencia sin política. Retención configurable (propuesta 30 días de eventos de laboratorio), exportación autorizada y borrado explícito. No afirmar inmutabilidad criptográfica si no existe; limitar permisos de escritura/lectura y documentar límites.

## 6. Requisitos no funcionales y seguridad
- RNF01: instalación reproducible en Linux/Windows con Docker Desktop/WSL2, bind loopback, healthchecks y migraciones; README para dependencias, arranque, parada, reinicio de fixtures y recuperación. Objetivo orientativo 8 GB RAM disponibles en equipo, no requisito medido; verificar recursos.
- RNF02: privacidad por diseño. No guardar passwords, tokens, claves privadas, query strings, mensajes brutos o trazas de navegación personal; minimizar logs y redactar errores. Limitar payload (p.ej. URL 2048 caracteres, mensaje 10 000 y máximo 20 URLs). Documentar parámetros y validar.
- RNF03: controles OWASP: ORM parametrizado, validación de entrada, escaping, CSP, protección CSRF, autorización a nivel de objeto, rate limit, gestión de sesiones, origen permitido, no secretos en repositorio, dependencia bloqueada y auditoría local. No usar HTML sin sanitizar. API no hace fetch, por diseño reduce SSRF; bloquear esquemas ajenos a HTTP(S) y probar ausencia de egress. En HTTP loopback identificar excepciones de seguridad; no producción.
- RNF04: disponibilidad: health y ready diferenciados; fallo de DB o modelo visible, no predicciones falsas. Errores manejados, sin stack traces al usuario. Estado de extensión degradado, reglas previas válidas se conservan.
- RNF05: rendimiento: medir latencia p50/p95 de análisis, carga de CPU/RAM si disponible y latencia añadida de navegación; objetivo orientativo p95 <= 500 ms para análisis local de URL caliente con 100 solicitudes secuenciales, sin garantizarlo; registrar hardware, warmup, muestra y método. Sin pruebas de carga agresivas.
- RNF06: mantenibilidad y calidad: lint, type checks, pruebas unitarias/integración/e2e, cobertura informativa, arquitectura documentada, interfaz accesible, español, commits revisables. Objetivo de cobertura >=80% en motor y verificación propia si viable; no confundir con garantía de seguridad.
- RNF07: autorización: tests exclusivamente en loopback, página neutra sin campos, dataset offline, no publicar servicios ni recolectar credenciales. Cumplir AGENTS.md.

## 7. Matriz inicial de riesgos (hipótesis, no hallazgos)
| Riesgo | Activo | Control | Riesgo residual |
|---|---|---|---|
| Engaño por enlace o mensaje | Identidad y datos | Heurística + ML + advertencia | Dominios nuevos, evasión, error de modelo |
| Navegación hacia destino identificado | Usuario | Regla MV3 previa y evidencia | Primera visita desconocida, extensión deshabilitada |
| Uso de contraseña expuesta | Cuenta ficticia | Passkey-only, verificación de origen | Dispositivo o sesión comprometidos |
| Sesión comprometida | Sesión | Expiración, revocación y auditoría | Compromiso antes de revocación |
| Falso positivo | Disponibilidad | Validación, umbrales, alcance de bloqueo | Bloqueos erróneos |
| Filtración de logs | Privacidad | Redacción, roles y retención | Acceso privilegiado indebido |
| Manipulación de modelos | Decisión | Artefactos confiables, hashes | Sesgo y cadena de suministro |

Asignar probabilidad e impacto 1–5 con justificación, riesgo = producto, antes/después como valoración argumentada y separada de resultados experimentales. No afirmar eliminación total de riesgo.

## 8. Protocolo y métricas
Unidad E1: muestra etiquetada; phishing positivo. VP: phishing clasificado positivo; FN: phishing clasificado negativo; FP: legítimo positivo; VN: legítimo negativo. Si hay abstenciones, reportar cobertura = decisiones emitidas/total, conteos por clase y métricas sobre decididas; también sensibilidad conservadora incluyendo phishing abstenciones como no detectado. Política de umbral fija antes de test.
- Detección/sensibilidad = VP/(VP+FN); precisión = VP/(VP+FP); exactitud = (VP+VN)/(VP+VN+FP+FN); F1 = 2VP/(2VP+FP+FN); tasa falsos positivos = FP/(FP+VN); falsos negativos = FN/(VP+FN). Porcentajes x100 excepto F1 si se reporta 0–1. N/D si denominador cero. Matriz de confusión y recuentos absolutos. Reportar por URL/mensaje, heurística/ML/híbrido; no mezclar tareas.
- E2: tasa prevención = navegaciones de riesgo bloqueadas antes de solicitud / navegaciones de riesgo intentadas; tasa bloqueo legítimo = navegaciones legítimas bloqueadas / legítimas intentadas. Verificar con servidor local y navegador; no confundir bloqueos con predicciones. Casos repetidos al menos 10 por clase/modo si viable, documentar repeticiones y no tratarlas como muestras independientes de diversidad. Registrar advertencias separadas.
- E3: tasa de autenticaciones por contraseña de fixture exitosa / intentos de prueba; tasa éxito legítimo passkey, rechazo de origen inválido y revocación comprobada. No llamar tasa de robo real a estos resultados. Comparar A/B con denominadores iguales y mismas condiciones. Reducción relativa = (tasa_A - tasa_B)/tasa_A x100 si tasa_A >0; diferencia absoluta en puntos porcentuales. Cuentas y sesiones ficticias.
- Latencia de análisis: tiempo monotónico desde inicio a resultado, p50/p95 y n. Bloqueo: resultado confirmado y si se mide duración, mismo reloj/runner. Repetir con estado limpio y anotar caché; no comparar relojes no sincronizados. Si se puede, intervalos de confianza Wilson por proporciones de muestras independientes, explicando límites.
- Exportar CSV/JSON con identificadores, etiquetas, predicciones, escenario, evidencia y configuración. Resultados académicos generados desde estos registros, no números hardcodeados.

## 9. Catálogo mínimo de pruebas y aceptación
| ID | Prueba | Resultado esperado (no obtenido todavía) |
|---|---|---|
| T01 | URL parsing, Unicode, formatos inválidos | Resultado reproducible o 4xx, sin salida de red |
| T02 | Señales de URL de marca ficticia | Razones y score según reglas |
| T03 | Split por grupos y pipeline | Sin intersección de grupos, ajuste solo train |
| T04 | Evaluación holdout y ausencia de modelo | Métricas reproducibles / fallback explícito |
| T05 | Mensaje con/ sin URL, límites | Clasificación/razones y redacción |
| T06 | Extensión en observación | Sin bloqueo y registro de análisis si ejecutado |
| T07 | Extensión en prevención | Regla previa, riesgo bloqueado y servidor sin petición |
| T08 | Navegación legítima y desactivación | Permitida, reglas retiradas |
| T09 | API no disponible | Estado degradado, reglas previas verificadas |
| T10 | Login fixture A vs passkey-only B | A acepta su contraseña, B rechaza password |
| T11 | WebAuthn válido | Registro y autenticación exitosos |
| T12 | WebAuthn negativo | Rechazo challenge/origen/firma/cuenta incorrectos |
| T13 | Sesión revocada y vencida | Acceso rechazado |
| T14 | RBAC, CSRF, límites, XSS y validación | Sin acceso indebido, datos escapados |
| T15 | Persistencia, migración, reinicio | Registros válidos después de reiniciar |
| T16 | Dashboard y export | Totales coinciden con registros; sin fórmulas activas |
| T17 | Runner A/B y métricas | Cálculo desde resultados, N/D correcto |
| T18 | Chrome y Edge manual | Evidencia por navegador y versión |

Cada prueba: ID, requisito, escenario, fecha UTC, entorno/versiones, precondición, pasos defensivos, expectativa, resultado real, duración si aplica, PASS/FAIL/PENDIENTE, ruta evidencia y limitación. Pruebas de seguridad solo locales y no destructivas.

## 10. Entregables académicos y trazabilidad del profesor
El informe final debe contener literalmente las cinco exigencias (como encabezados o matriz de trazabilidad):

1. **Describa paso a paso qué hizo, qué herramientas utilizó y qué configuraciones o procedimientos realizó.** Evidencias: README, diagramas, bitácora, versiones, configuraciones y manual técnico.
2. **Explique los problemas que surgieron y cómo los abordó.** Evidencias: registro real de problemas (síntoma, causa confirmada o hipótesis, cambio, reprueba y estado), decisiones y limitaciones.
3. **Presente las evidencias, pruebas, capturas de pantalla o mediciones que permitan observar los resultados de la solución.** Evidencias: archivos de pruebas, logs redactados, capturas reales, matriz de casos, exportaciones y gráficas.
4. **Compare la situación inicial con los resultados finales e indique si el problema fue solucionado total o parcialmente, o si se logró reducir el riesgo.** Evidencias: E1/E2/E3, comparación con denominadores, fallos y riesgo residual. No concluir reducción sin evidencia.
5. **Explique qué medidas adicionales deberían implementarse.** Proponer actualización de modelos, reputación autorizada, SPF/DKIM/DMARC, políticas IAM/recuperación robusta, protección de dispositivos, HTTPS real, auditoría y capacitación; justificar prioridades sin declararlas implementadas.

Entregar código completo, README, AGENTS/REQUIREMENTS/PLAN/PROJECT_STATUS, `.env.example`, lockfiles, Compose, scripts, migraciones, frontend, extensión unpacked, artefactos ML confiables o entrenamiento reproducible, datasheets/licencias, diagramas arquitectura/ER/secuencia, matriz de riesgos y trazabilidad, plan y resultados de pruebas, bitácora, evidencias, manual usuario/técnico, informe (plantilla si falta evidencia), diapositivas o guion de sustentación y ZIP final sin secretos, datos sensibles ni datasets no redistribuibles.

## 11. Criterio de aceptación del producto
Todos los RF01–RF08 deben tener criterios verificables. El MVP no equivale a entrega final. Para declarar finalizado: instalación reproducida; análisis estático, entrenamiento evaluado, mensajes, extensión en Chrome/Edge, portal, passkeys, dashboard y experimentos funcionando según alcance; seguridad y privacidad validadas; evidencia de antes/después y documentación completa. Si hay criterios pendientes por entorno/dataset, declarar entrega parcial y enumerar limitaciones. No exigir 100% detección ni prometer protección absoluta.

## 12. Referencias técnicas iniciales
- OpenAI, trabajo iterativo y AGENTS.md: https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex
- Chrome, declarativeNetRequest: https://developer.chrome.com/docs/extensions/reference/api/declarativeNetRequest
- Chrome, migración de listeners bloqueantes: https://developer.chrome.com/docs/extensions/develop/migrate/blocking-web-requests
- Yubico, python-fido2: https://developers.yubico.com/python-fido2/
- Yubico, API servidor: https://developers.yubico.com/python-fido2/API_Documentation/autoapi/fido2/server/index.html
- scikit-learn, prevención de fuga de datos: https://scikit-learn.org/stable/common_pitfalls.html
- Consultar también documentación oficial de WebAuthn, Microsoft Edge, FastAPI, PostgreSQL, OWASP y Playwright para las versiones concretas; registrar fecha de consulta y referencias en el informe. No asumir certificación o conformidad formal.
