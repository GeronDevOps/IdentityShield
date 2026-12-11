# Portal de Lumenvalle y passkeys

Lumenvalle es una empresa ficticia del laboratorio. El portal está en `http://localhost:8080/portal` y el panel administrativo en `http://localhost:8080/`. Cada acceso usa su propia cookie y sus propias rutas de autenticación. El servidor comprueba el rol en cada operación protegida.

## Crear las cuentas A y B

El [arranque persistente de Windows](../README.md#arranque-persistente-en-windows) crea ambas cuentas automáticamente. Usa `& ./.venv/Scripts/python.exe scripts/windows_lab.py access` para ver la contraseña de A y `& ./.venv/Scripts/python.exe scripts/windows_lab.py enrollment` para emitir el código de B desde tu terminal local.

Con la base activa y migrada según el [README](../README.md), ejecuta el aprovisionamiento local.

```powershell
docker compose run --rm migrate python -m app.auth.lab_accounts
```

- `cuenta_a` usa una contraseña ficticia aleatoria. El CLI la muestra al crear la cuenta. Para el escenario A/B, usa ese mismo valor local de la fixture en las pruebas de ambos mecanismos de contraseña.
- `cuenta_b` usa una passkey. El CLI emite un código de enrolamiento de 15 minutos. Abre **Registrar passkey**, escribe `cuenta_b`, introduce el código y completa el paso de verificación que muestra el navegador. Después entra desde **Passkey**.

El CLI idempotente deja las cuentas existentes intactas. Un operador con acceso a migraciones puede emitir un nuevo código de enrolamiento para B antes de registrar su primera passkey con `docker compose run --rm migrate python -m app.auth.lab_accounts --renew-enrollment`. La renovación invalida códigos y retos de registro anteriores. Una vez registrada la passkey, la recuperación y las credenciales de respaldo quedan fuera de esta fase. El entorno de prueba usa cuentas y artefactos ficticios.

## Sesiones

El portal muestra el perfil, contenido ficticio y hasta cien sesiones activas propias. Una sesión se puede revocar desde la lista. Al revocar la actual o cerrar sesión, el portal vuelve al formulario de acceso. El identificador visible o devuelto por el API es un UUID de sesión distinto del token opaco de la cookie.

La cookie es HttpOnly y SameSite Strict. En la configuración HTTP de loopback se usa sin `Secure`; en HTTPS se activa `Secure`. La sesión caduca tras ocho horas o 30 minutos de inactividad. El acceso rotatorio invalida la sesión anterior del mismo ámbito en ese navegador. Las mutaciones autenticadas requieren el origen exacto y el token CSRF. Los eventos de creación y revocación conservan el UUID correlacionado. Contraseñas, cookies, códigos de enrolamiento y paquetes WebAuthn completos quedan fuera de los eventos.

| Ruta bajo `/api/v1` | Acceso |
|---|---|
| `POST /portal/auth/login` | Cuenta ficticia de contraseña, origen exacto y límite de intentos |
| `GET /portal/auth/me` y `GET /portal/workspace` | Cookie del portal y rol `user` |
| `POST /portal/auth/logout` | Sesión del portal, origen exacto y CSRF |
| `POST /auth/passkeys/register/options` y `/register/verify` | Código de enrolamiento, cuenta y origen exacto |
| `POST /auth/passkeys/login/options` y `/login/verify` | Ceremonia WebAuthn de la cuenta declarada |
| `GET /sessions` y `DELETE /sessions/{id}` | Sesiones propias. La revocación requiere origen exacto y CSRF |
| `GET /admin/portal/sessions` y `DELETE /admin/portal/sessions/{id}` | Cookie administrativa y rol `admin`. Se limita a sesiones del portal. La revocación requiere origen exacto y CSRF |

La consola administrativa mantiene los contratos `/auth/login`, `/auth/me` y `/auth/logout`.

El portal limita las solicitudes de contraseña a ocho por minuto. Los endpoints para solicitar un reto y para verificarlo tienen cada uno un límite de veinte por minuto. Estos límites se aplican por operación en el proceso local del laboratorio.

## Controles de WebAuthn

El RP ID es `localhost` y el backend exige como origen de cliente exactamente el configurado en `IDENTITYSHIELD_ORIGIN`. Se usa `navigator.credentials.create/get` y `python-fido2` para validar los tipos WebAuthn, challenge, origen, RP ID hash, presencia de usuario, verificación de usuario y firma de autenticación. El servidor exige una credencial residente ES256 y una atestación sin verificación de fabricante. Se compara el `userHandle` de autenticación con el UUID interno de la cuenta y solo se carga la clave pública asociada a esa cuenta. También se rechazan las respuestas marcadas como cross-origin.

Los retos expiran a los 120 segundos. Cada reto está asociado a una operación y a la cuenta o al flujo de acceso. En el registro se vincula además con la generación del código de enrolamiento. PostgreSQL consume el reto bajo bloqueo transaccional, limpia su estado y rechaza el reuso aunque la verificación previa haya fallado. El backend guarda la clave pública en COSE, el ID de credencial y el contador. Un contador cero continuo se admite para autenticadores sin contador. Si aparece un retroceso o falta de avance cuando se esperaba contador, se registra la anomalía y se deniega ese intento.

## Repetir la prueba local

Con el frontend compilado y los binarios locales preparados según el [manual técnico](manual-tecnico.md#verificación-nativa-opcional-en-windows), libera los puertos de laboratorio 55432, 8000, 8080 y 8081. Ejecuta el verificador desde la raíz.

```powershell
& ./.venv/Scripts/python.exe scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --iam-lab
```

La prueba usa un clúster separado y Chromium con el dominio WebAuthn de DevTools y un autenticador virtual. Las pruebas negativas usan solo respuestas de la cuenta ficticia en el laboratorio. La validación con Windows Hello o una llave física se hace en un perfil de laboratorio, aceptando las verificaciones personales directamente en el equipo. Para repetirla, aprovisiona B en una base dedicada, enrola en `localhost` y comprueba un inicio de sesión, una revocación y el rechazo de acceso desde otro origen. Anota versión de navegador, autenticador y resultado sin guardar el PIN ni paquetes WebAuthn.

Referencias consultadas el 2026-12-04. [Fido2Server de Yubico](https://developers.yubico.com/python-fido2/API_Documentation/autoapi/fido2/server/index.html) · [Especificación WebAuthn](https://www.w3.org/TR/webauthn-3/) · [Autenticador virtual de Chromium](https://chromedevtools.github.io/devtools-protocol/tot/WebAuthn/).
