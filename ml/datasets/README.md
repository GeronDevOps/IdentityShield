# Datos de entrenamiento

`fixtures/url.csv` y `fixtures/message.csv` son datos sintéticos originales, generados por `fixtures/generate.py`. Cada CSV parte de ocho plantillas por clase y dos variantes por plantilla. La clase, el idioma y los patrones se eligieron para ejercitar el pipeline. Los resultados con estas muestras son pruebas de funcionamiento. El manifiesto de cada tarea identifica procedencia, versión, limitaciones, licencia y SHA-256.

La entrega académica incluye estas dos fixtures originales y su generador. El entrenamiento a partir de ellas reproduce el contrato de artefactos locales sin adjuntar archivos de modelo ejecutables. Los nombres y enlaces presentes en las fixtures pertenecen al diseño del laboratorio y se usan como cadenas estáticas. Las referencias que siguen describen fuentes ajenas al ZIP.

## Datos externos pendientes

- URLs. UCI documenta que PhiUSIIL contiene cadenas URL y atributos derivados de las páginas y publica la ficha bajo CC BY 4.0. Se puede evaluar un extracto autorizado que contenga las cadenas y sus etiquetas. Las variables calculadas por el proveedor quedan fuera del pipeline. Se requiere revisar identificadores personales o secretos en la autoridad, la ruta y los parámetros, y registrar sesgos del periodo y de las fuentes. [Ficha UCI 967](https://archive.ics.uci.edu/dataset/967/phiusiil%2Bphishing%2Burl%2Bdataset).
- Mensajes. Se requiere etiquetado específico de phishing, una fuente de entrenamiento y agrupación por campaña o plantilla. La ficha de Zenodo consultada describe un conjunto destinado a evaluación y conformado principalmente por plantillas sintéticas, con un subconjunto de comunicaciones personales desidentificadas por sus autores. Se dejó como referencia documental. [Ficha del corpus de validación](https://zenodo.org/records/23954793).

Antes de entrenar, coloca cada CSV autorizado en `ml/datasets/local/` con su manifiesto. Registra la procedencia y licencia verificadas, la referencia de autorización y revisión sin datos personales, las limitaciones de fuente e idioma y el SHA-256 del archivo revisado. El repositorio omite esta carpeta y los artefactos de entrenamiento. Las muestras permanecen como cadenas estáticas durante carga, preparación y análisis.

## Formato

CSV UTF-8 con encabezado `sample_id,text,label,group_id,source` y, opcionalmente al final, `collected_at` en ISO 8601. Las etiquetas son `legitimate` y `phishing`. `sample_id` es único. `group_id` es global para el corpus y agrupa campañas o plantillas equivalentes. Cada `source` debe estar declarada en el manifiesto. Para datos externos, usa `"kind": "authorized"` en el manifiesto únicamente después de la revisión documentada. Las fichas de `fixtures/` muestran el esquema completo.

El CLI admite hasta 50 000 filas y 128 MiB por CSV. Si el original supera el límite, documenta una selección reproducible por grupos antes de ejecutar el CLI. Conserva ambas etiquetas en suficientes grupos y respeta el carácter independiente del holdout. El export usa identificadores derivados del original y omite las cadenas y los mensajes.
