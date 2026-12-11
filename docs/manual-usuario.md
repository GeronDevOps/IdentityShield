# Manual de usuario · análisis de URLs y mensajes

1. Entra en `http://localhost:8080` con el administrador ficticio aprovisionado en [el README](../README.md).
2. Pega una URL ficticia en **Analizador de URLs** y pulsa **Analizar URL**. Usa HTTP o HTTPS. Puedes introducir hasta 2048 caracteres.
3. Lee el riesgo, la recomendación y las señales. Un puntaje más alto indica que esta política encontró más señales o señales con más peso. El destino aparece como texto.
4. Consulta **Historial** para ver la decisión persistida, el puntaje y la hora UTC. **Actualizar** solicita los datos nuevos del servidor.
5. Pulsa **Cerrar sesión** cuando termines. Si la sesión venció, inicia sesión de nuevo.

Si el servicio está temporalmente caído, el historial muestra un error y ofrece actualizar. El aviso de formato indica que debes revisar la cadena ingresada.

## Analizar un mensaje ficticio

1. Abre **Analizador de mensajes** y pega un texto ficticio de hasta 10 000 caracteres.
2. Pulsa **Analizar mensaje**. El resultado muestra las señales textuales, el estado del modelo y las URLs que se pudieron analizar. Abre el detalle de un origen para revisar sus razones.
3. En el historial aparece una fila **Mensaje** con el riesgo y la hora. El registro conserva las razones y los orígenes redactados. El texto que pegaste se descarta.

Si ves **Modelo no disponible**, la recomendación proviene de la heurística. Si el modelo se abstiene, puedes revisar las señales del texto y los detalles de sus enlaces.

## Consultar y exportar la actividad

1. En **Resumen**, aplica los filtros de fechas UTC, fuente, severidad, modo u origen de datos. Usa **Limpiar** para volver a todos los registros.
2. Abre **Incidentes y alertas** para consultar eventos y sus referencias. **Extensión** muestra la política publicada y los reportes del cliente.
3. En **Identidades y sesiones**, localiza la cuenta ficticia y confirma la revocación de la sesión elegida. La cuenta puede iniciar una nueva sesión con su método autorizado.
4. Usa **Exportar CSV** o **Exportar JSON** en el resumen, historial, incidentes o resultados de una corrida. **Auditoría** lista la acción.

[Métricas, estados y alcance del dashboard](dashboard.md).
