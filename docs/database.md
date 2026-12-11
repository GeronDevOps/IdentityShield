# Base de datos

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : posee
    USERS ||--o| PASSKEY_CREDENTIALS : registra
    USERS ||--o| PASSKEY_ENROLLMENTS : autoriza
    USERS |o--o{ WEBAUTHN_CHALLENGES : vincula
    USERS ||--o{ ANALYSES : realiza
    USERS |o--o{ SECURITY_EVENTS : origina
    ANALYSES |o--o{ SECURITY_EVENTS : documenta
    POLICIES ||--o{ ANALYSES : rige
    MODEL_VERSIONS |o--o{ ANALYSES : referencia
    EXTENSION_CLIENTS |o--o{ SECURITY_EVENTS : reporta
    EXPERIMENT_RUNS ||--o{ EXPERIMENT_RESULTS : contiene
```

Alembic versiona el esquema y carga la política inicial. La cuenta de ejecución consulta usuarios y políticas, opera sus sesiones e inserta análisis y eventos. La cuenta de migración instala el esquema y se usa para aprovisionar el administrador. El servidor usa UTC. Las sesiones guardan solo hashes del identificador opaco. El análisis y su evento se confirman juntos. El volumen conserva registros al ejecutar `docker compose down`.

En el laboratorio deben usarse exclusivamente cuentas y entradas ficticias. [Retención de eventos y exportación](dashboard.md).

La revisión `0002_message_ml` conserva los análisis históricos y les asigna `no_evaluado` para ML. Los registros nuevos distinguen URL y mensaje. `redacted_input` es nulo para mensajes. Los detalles contienen orígenes redactados de enlaces y resultados de estructura validada. Cada análisis y su evento se siguen escribiendo juntos. `model_versions` registra la procedencia mínima de un artefacto utilizado y su identidad mediante SHA-256. El rol de aplicación puede consultar e insertar versiones. La migración impide retroceder si se perdería evidencia de fase 2.

La revisión `0003_extension_lab` agrega credenciales opacas de extensión con hash SHA-256, caducidad y revocación, y carga una política de navegación acotada. El rol API puede consultar clientes, pero el aprovisionamiento y la revocación usan la cuenta de migración. Los identificadores de reportes del navegador se deduplican por cliente. Los eventos de instalación y retirada se conservan como `client_reported`. La evidencia de navegación confirmada procede de Chromium y del contador neutro de laboratorio.

La revisión `0004_portal_webauthn` agrega `passkey_credentials`, `passkey_enrollments` y `webauthn_challenges`. Cada clave pública y código de enrolamiento se asocian por FK a `users`. Los códigos son hashes revocables y vinculados a una generación. Los retos se consumen bajo bloqueo de fila y se borra su estado al finalizar un intento. El rol API puede leer, crear y actualizar los campos necesarios para las ceremonias. El aprovisionamiento de usuarios y códigos sigue reservado al operador de migraciones. Se mantiene la tabla común de sesiones opacas y el canal se aísla por cookie y rol.

La revisión `0005_security_dashboard` incorpora `experiment_runs`, `experiment_results`, índices para consultas de eventos y la vista `audit_logs` sobre acciones de seguridad. El rol API puede leer la vista, las tablas de experimentos y las columnas necesarias para las proyecciones. La carga de corridas y pruebas de bloqueo usa el rol propietario. La revisión conserva las filas anteriores y rechaza un retroceso que descarte corridas.
