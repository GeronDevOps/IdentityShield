# Entrega y reproducción

La entrega reúne la implementación, los lockfiles, el informe, el guion, las guías, las fixtures originales y las evidencias redactadas. El ZIP se abre en una carpeta raíz `IdentityShield` y lleva un inventario interno `MANIFEST.sha256`. Los entornos, perfiles, bases de datos, binarios de herramientas, artefactos ejecutables de ML, datasets autorizados de terceros y archivos de configuración generados localmente se preparan fuera de la distribución.

## Documentos de lectura

- [Informe académico con las cinco exigencias](reports/informe-final.md)
- [Guion de sustentación de 9 min 20 s](reports/guion-sustentacion.md)
- [Matriz de aceptación y trazabilidad](trazabilidad.md)
- [Pruebas de la fase de entrega](evidence/fase-7.md)

## Verificar el archivo

Verifica el SHA-256 externo antes de extraer con la utilidad de tu sistema. Desde una copia de confianza del proyecto también puedes comprobar la integridad y el inventario interno.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath entrega/IdentityShield-entrega.zip
python scripts/package_delivery.py verify entrega/IdentityShield-entrega.zip
```

Para reconstruir, ejecuta `python scripts/package_delivery.py build ENTREGA_NUEVA.zip` en una copia fuente. El empaquetador requiere una ruta nueva. Selecciona archivos por rutas y tipos admitidos, verifica entradas regulares, busca marcadores de material sensible en los archivos de texto y coteja los hashes al releer el ZIP. Las capturas distribuidas forman parte del registro de evidencias revisado. El manifiesto permite comprobar integridad respecto del archivo recibido. La procedencia depende del origen de la entrega y del SHA-256 comunicado por separado.

## Preparar una extracción nueva

1. Extrae el ZIP en una carpeta local y entra en `IdentityShield`. Genera las variables del laboratorio en esa carpeta cuando uses Compose. [Arranque y recuperación](../README.md).
2. Instala las dependencias en un entorno Python 3.12 nuevo desde `backend/requirements-test.lock` para backend o desde `ml/requirements.lock` para backend y ML. Usa `--require-hashes` y Node 24 con `npm ci` desde `frontend`. [Manual técnico](manual-tecnico.md).
3. Para reproducir los ensayos de navegador en Windows, prepara de forma separada los binarios de PostgreSQL y el Chromium de Playwright. El runner usa puertos de loopback, crea su estado temporal y detiene sus propios procesos. [Verificación nativa](manual-tecnico.md#verificación-nativa-opcional-en-windows).
4. Genera los modelos desde las fixtures con el procedimiento de entrenamiento y usa los hashes de sus tarjetas. Los datos externos autorizados siguen en el equipo del operador. [Manual de ML](ml.md) · [Evaluación](evaluacion.md).
5. Para revisar los resultados ya publicados, abre [T17](evidence/fase-6.md) o regenera el informe sin acceso a los datasets. El directorio de evidencia contiene las entradas redactadas de la regeneración.

## Aceptación pendiente

| Pendiente | Recurso necesario | Evidencia para cerrar |
|---|---|---|
| E1 externo de URL y mensaje | Dos corpus autorizados y sin datos personales, con etiquetas, grupos, licencia, procedencia y SHA-256 | Comparación heurística, ML e híbrido en el holdout por grupos. [Formato](../ml/datasets/README.md) |
| T18 | Chrome y Edge comerciales en perfiles de laboratorio | Registro separado por navegador, advertencia observada, contador de destino y retirada de la regla. [Procedimiento](extension.md#instalar-manualmente-en-chrome-y-edge-t18) |
| Autenticador físico | Windows Hello o llave compatible y la presencia del operador | Enrolamiento, acceso y revocación de una cuenta ficticia. [Procedimiento](portal-iam.md#repetir-la-prueba-local) |
| Despliegue con Docker Engine y Nginx | Motor y recursos disponibles en Linux o Windows con contenedores Linux | Construcción y arranque, salud del stack, redes, montajes y persistencia, y parada conservando el volumen. [Arranque](../README.md#arranque-local) |
