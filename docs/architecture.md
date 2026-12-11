# Arquitectura del laboratorio

```mermaid
flowchart LR
    B[Navegador local] -->|127.0.0.1:8080| P[Nginx y SPA React]
    P -->|API v1 · red interna| A[FastAPI]
    Mv3[Extensión MV3] -->|Política y host de laboratorio| P
    Mv3 -->|Regla previa en el navegador| L[Sitio neutro 127.0.0.1:8081]
    A --> E[Motor estático URL]
    A --> X[Motor estático de mensajes]
    X --> E
    T[Entrenamiento offline · CSV autorizado] --> R[Artefactos locales aprobados]
    R --> A
    A -->|Rol de ejecución| D[(PostgreSQL privado)]
    M[Alembic y provisión CLI] -->|Rol de migración| D
```

```mermaid
sequenceDiagram
    actor U as Administrador ficticio
    participant F as SPA del laboratorio
    participant A as API
    participant E as Motor URL
    participant D as PostgreSQL
    U->>F: Pega una cadena URL de prueba
    F->>A: POST con cookie y CSRF
    A->>D: Comprueba sesión y política
    A->>E: Analiza cadena en memoria
    E-->>A: Razones, decisión y origen URL redactado
    A->>D: Inserta análisis y evento en una transacción
    D-->>A: Confirma transacción
    A-->>F: Devuelve resultado confirmado
    F->>A: Lee historial y resumen autorizados
```

La API carece de un cliente HTTP para destinos analizados. El frontend asigna el resultado a nodos de texto. Los modelos se entrenan offline y solo se cargan con aprobación explícita de la tarjeta. Un mensaje genera un análisis y su evento. Las URLs embebidas forman parte del mismo resultado. La extensión contacta al API de loopback bajo un token de alcance limitado. El sitio neutro conserva contadores independientes de lo que reporta la extensión. El portal de fase 4 incorpora sesiones separadas del panel, cuentas A/B y WebAuthn ligado al RP `localhost`.

El dashboard de fase 5 consulta agregados y eventos de PostgreSQL, y carga las gráficas bajo demanda. El backend agrega una alerta para un análisis de riesgo alto en su misma transacción. Las confirmaciones de bloqueo y las corridas registradas llegan desde archivos de evidencia mediante una CLI local operada con el rol propietario. El dashboard puede consultarlas y exportarlas con autenticación administrativa.

## Secuencia de acceso con passkey

```mermaid
sequenceDiagram
    actor U as Cuenta ficticia B
    participant P as Portal de laboratorio
    participant F as Autenticador
    participant A as API y python-fido2
    participant D as PostgreSQL
    U->>P: Selecciona acceso con passkey
    P->>A: Solicita opciones de autenticación
    A->>D: Registra reto de un solo uso y su expiración
    A-->>P: Opciones WebAuthn
    P->>F: navigator.credentials.get con verificación de usuario
    F-->>P: Aserción firmada
    P->>A: Envía respuesta WebAuthn
    A->>D: Consume reto y consulta clave pública
    A->>A: Comprueba origen, RP ID, firma y cuenta
    alt Verificación válida
        A->>D: Registra sesión y auditoría
        A-->>P: Cookie de sesión
    else Verificación rechazada
        A-->>P: Respuesta de acceso denegado
    end
```
