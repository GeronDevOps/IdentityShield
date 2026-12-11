# Modelo de amenazas

Activos: cuentas ficticias, cookies, integridad de decisiones y registros, y disponibilidad del laboratorio. Límites: navegador a proxy, proxy a API, API a BD y operador a CLI. Todo contenido de análisis y toda cabecera del navegador se consideran no confiables.

| Amenaza | Escenario del laboratorio | Control verificable |
|---|---|---|
| Suplantación | Acceso administrativo con credenciales inválidas | Argon2id, error genérico, límite de intentos y sesión de corta duración |
| Manipulación | Inserciones no autorizadas o análisis sin evento | Rol administrativo, CSRF, identificadores y transacción |
| Repudio | Pérdida de relación entre decisión y actor | Actor, correlación, versión y hora UTC en BD |
| Divulgación | Entrada con secretos o contenido interpretado como HTML | Redacción estructural, React escapa texto, CSP y logs minimizados |
| Denegación de servicio | URL enorme, login repetido o BD caída | Límites de cuerpo/tasa y endpoints de salud separados |
| Elevación | Un usuario atraviesa el límite de administración | Roles validados, origen fijo, cookies HttpOnly y rol DB limitado |
| Acceso a destinos | La URL se interpreta como destino de conexión | Parsing local, pruebas con sockets instrumentados y red interna |
| Uso de contraseña expuesta | Un valor ficticio preconocido se presenta a las cuentas A y B | B exige passkey. El endpoint de contraseñas valida Argon2id para las cuentas autorizadas de A y limita intentos. |
| Reuso o sustitución de ceremonia | Se presenta un reto vencido, ajeno, consumido o de otra operación | Reto de 120 segundos, consumo transaccional y asociación con cuenta y operación. El registro añade la generación de enrolamiento. |
| Origen o identidad impropios | Aserción con origen, firma, RP ID o cuenta incorrectos | python-fido2 verifica el reto, origen exacto, RP ID hash y firma. La API comprueba el identificador de usuario y la pertenencia de la credencial. |
| Sesión robada o uso fuera de rol | Un navegador conserva una cookie de una sesión revocada o la presenta en el ámbito incorrecto | Cookies por ámbito, validación de rol, expiración absoluta y por inactividad, rotación, auditoría y revocación. |
| Manipulación de evidencia | Un reporte de instalación se interpreta como una prevención observada | Importación local restringida al operador y evidencia combinada del navegador y servidor. Cada caso se registra una vez. |
| Exportación indebida | Una cuenta del portal enumera eventos o descarga resultados | Rutas administrativas, control de permisos de objeto en sesiones, CSRF para descargas y auditoría de exportación. |
| Fórmulas en hojas de cálculo | Un valor exportado se interpreta como fórmula al abrir el CSV | Celdas entrecomilladas, operaciones textuales neutralizadas y campos permitidos por tipo de exportación. |

La auditoría proyecta eventos de PostgreSQL y su integridad depende de los permisos del clúster y la custodia de las evidencias importadas. Un operador con privilegios de propietario puede modificar la base. El laboratorio no cuenta con un almacén externo de solo escritura.

Supuestos: host de laboratorio bajo control, navegador actualizado y fixtures ficticias. Se excluyen accesos a sistemas externos, cambios al navegador, clones de marcas y captura de credenciales. HTTPS, autenticadores y extensión requieren validaciones propias en sus fases.
