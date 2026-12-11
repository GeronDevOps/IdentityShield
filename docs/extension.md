# Extensión MV3 y sitio neutro · fase 3

## Arranque del laboratorio

Para el [laboratorio persistente de Windows](../README.md#arranque-persistente-en-windows), inicia con `Start-IdentityShield.ps1`. Emite cada token con `& ./.venv/Scripts/python.exe scripts/windows_lab.py issue-extension chrome_lab` o `edge_lab` y revócalo con `revoke-extension UUID_DEL_CLIENTE`. Para el ensayo automatizado de la caída de API en Windows, detén el laboratorio persistente y ejecuta el verificador del manual técnico con `--extension-lab`.

Prepara el `.env` y el entorno base según el [README](../README.md). Desde la raíz, inicia el portal, la API, PostgreSQL y el sitio neutro con la configuración combinada de Compose.

```powershell
docker compose -f compose.yaml -f compose.lab.yaml config --quiet
docker compose -f compose.yaml -f compose.lab.yaml up -d --build
docker compose -f compose.yaml -f compose.lab.yaml ps
docker compose -f compose.yaml -f compose.lab.yaml run --rm migrate python -m app.auth.extension_clients issue chrome_lab
```

Usa `edge_lab` para emitir otro cliente para Edge. Cada token generado vale ocho horas y permite consultar la política, analizar un host de laboratorio y reportar instalaciones o retiradas. Conserva el UUID mostrado para revocar el cliente si quieres terminar la sesión antes del vencimiento.

```powershell
docker compose -f compose.yaml -f compose.lab.yaml run --rm migrate python -m app.auth.extension_clients revoke UUID_DEL_CLIENTE
```

En ejecución nativa, el sitio neutro se puede iniciar con `& ./.venv/Scripts/python.exe lab/neutral-site/server.py`. El portal usa `http://localhost:8080` y el sitio neutro `http://127.0.0.1:8081`. La clave pública del manifiesto fija el identificador `lfnpgefhclgbmaohidcoehoochpdimnm` en ambos navegadores. La API concede CORS solo a ese origen y solo en los tres endpoints de la extensión. El proxy y el worker usan el origen configurado de `localhost:8080`.

## Instalar manualmente en Chrome y Edge (T18)

1. Crea y selecciona un perfil de laboratorio en Chrome. En ese perfil abre `chrome://extensions`, habilita **Modo de desarrollador** y elige **Cargar descomprimida**. Selecciona la carpeta `extension` del proyecto. Comprueba que la extensión aparece habilitada y que su ID coincide con el de este documento. [Documentación de Chrome](https://developer.chrome.com/docs/extensions/get-started/tutorial/hello-world#load-unpacked).
2. Repite en Edge con un perfil de laboratorio distinto en `edge://extensions`. Activa **Modo de desarrollador** y usa **Cargar descomprimida** para seleccionar la misma carpeta. Comprueba el ID y registra la versión de Edge. [Documentación de Microsoft Edge](https://learn.microsoft.com/en-us/microsoft-edge/extensions/getting-started/extension-sideloading).
3. Abre el popup en cada navegador, pega el token del cliente en el campo de conexión y pulsa **Conectar**. Debe quedar en **Observación** con cero reglas y sincronización verificada. El token queda en el almacenamiento de sesión de la extensión. Si reinicias el navegador, pega una credencial vigente para sincronizar o analizar de nuevo.
4. Abre `http://127.0.0.1:8081/legitimo`. Desde esa pestaña usa **Pestaña activa** y pulsa **Analizar host**. Verifica que la pantalla muestre `127.0.0.1` y `alcance host-only`. El caso de uso conserva los detalles del análisis en un evento, con el host de laboratorio y las señales. El popup también permite seleccionar uno de los dos hosts localmente.
5. Ejecuta los casos de la tabla siguiente en cada perfil y registra un identificador nuevo para cada intento. Si el servidor sigue activo entre navegadores, usa `manual-ca` a `manual-cg` para Chrome y `manual-ea` a `manual-eg` para Edge en lugar de los ejemplos de la tabla. Consulta `http://127.0.0.1:8081/evidence` antes y después sin recargar el destino. Los contadores distinguen rutas y casos. Se reinician al detener el sitio neutro.

| Caso | Acción | Comprobación esperada |
|---|---|---|
| T06 | En observación abre `/riesgo?case=manual-a` | Se muestra la página neutra y el registro de la ruta aumenta en uno. |
| T07 | En el popup pulsa **Activar prevención** y espera a que figure una regla verificada. Abre `/riesgo?case=manual-b` | El navegador muestra **Advertencia de laboratorio**, y el contador de riesgo y el contador de ese caso siguen iguales. |
| T08 | En prevención abre `/legitimo?case=manual-c`, `/riesgo-info?case=manual-d` y comprueba el portal y `/api/v1/health`. Después pasa a **Observación** y visita `/riesgo?case=manual-e` | La ruta legítima y la vecina llegan al sitio neutro. Portal y API siguen accesibles. Tras retirar la regla, la ruta de riesgo vuelve a llegar al servidor. |
| T09 | Vuelve a activar prevención y detén la API de laboratorio con `docker compose -f compose.yaml -f compose.lab.yaml stop api`. Pulsa **Sincronizar** en el popup e intenta analizar el host. Abre `/riesgo?case=manual-f`. Cambia a **Observación** y abre `/riesgo?case=manual-g` | La sincronización figura degradada, el análisis informa que la API no está disponible, y la regla previa se mantiene. La redirección sigue acompañada de delta cero. Tras desactivar, la ruta llega al servidor con la API todavía caída. |

Al finalizar la demostración, vuelve a **Observación**, revoca los tokens emitidos y quita la extensión del perfil de laboratorio desde la página de extensiones de cada navegador. Para detener el laboratorio usa `docker compose -f compose.yaml -f compose.lab.yaml down`, que conserva el volumen de PostgreSQL. Si solo quieres recuperar la API, usa `docker compose -f compose.yaml -f compose.lab.yaml start api`.

## Alcance de la verificación

- La prevención es opt-in. Instala una regla `declarativeNetRequest` para `main_frame`, con esquema, host, puerto y ruta fijados. Excluye el portal y la API. La página de advertencia carece de campos y de acceso al destino anterior. No se inspecciona contenido de páginas ni se intercepta el tráfico de solicitudes.
- La política persistida solo conserva versión, exclusión y destino neutro. El token se guarda en memoria de sesión y la API almacena su SHA-256. El análisis transmite el host autorizado. Los reportes de navegador se guardan como eventos de cliente y no aceptan el tipo `block_confirmed`.
- La versión de Chromium incluida en Playwright ejecuta las pruebas automatizadas con perfil aislado. Chrome y Edge comerciales tienen restricciones para cargar extensiones por argumentos de lanzamiento, documentadas por Playwright. Sigue el procedimiento manual en los dos navegadores antes de declarar T18 aprobado. [Pruebas de extensiones en Playwright](https://playwright.dev/docs/chrome-extensions) · [reglas declarativas en Chrome](https://developer.chrome.com/docs/extensions/reference/api/declarativeNetRequest).

## Repetir T06–T09 sin Docker en Windows

Prepara el [entorno nativo](manual-tecnico.md#verificación-nativa-opcional-en-windows), compila el frontend y comprueba que 8080, 8081, 8000 y 55432 estén libres. La instalación de `chromium --no-shell` incluye el navegador completo que admite extensiones.

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD/.cache/browsers"
& ./frontend/node_modules/.bin/playwright.cmd install chromium --no-shell
npm --prefix extension test
& ./.venv/Scripts/python.exe -m pytest -q lab/neutral-site/test_server.py
& ./.venv/Scripts/python.exe scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --extension-lab
```

El verificador arranca un clúster PostgreSQL temporal, la API, el portal y el sitio neutro. Detiene la API en el paso de indisponibilidad y termina los procesos del ensayo. Playwright guarda comparaciones de contadores y capturas en `frontend/test-results`; conserva las evidencias validadas fuera de esa carpeta antes de repetir la prueba.
