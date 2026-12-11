# Entrenamiento e inferencia · fase 2

## Ejecutar el entrenamiento offline

Desde la raíz, prepara Python 3.12 y el entorno `.venv` descritos en el README. Estos comandos de PowerShell ejecutan la prueba con fixtures.

```powershell
& ./.venv/Scripts/python.exe -m pip install --require-hashes -r ml/requirements.lock
$env:PYTHONPATH = 'backend'
& ./.venv/Scripts/python.exe -m ml.src.train --task url --dataset ml/datasets/fixtures/url.csv --manifest ml/datasets/fixtures/url.json --config ml/configs/train.json --seed 1729 --output ml/artifacts/ensayo-local/url
& ./.venv/Scripts/python.exe -m ml.src.train --task message --dataset ml/datasets/fixtures/message.csv --manifest ml/datasets/fixtures/message.json --config ml/configs/train.json --seed 1729 --output ml/artifacts/ensayo-local/message
& ./.venv/Scripts/python.exe -m pytest -q ml/tests
```

En Linux usa `PYTHONPATH=backend` y `.venv/bin/python`. Si el entorno portable existente se creó sin pip, el comando equivalente desde la raíz es `uv pip sync --python .venv/Scripts/python.exe --require-hashes ml/requirements.lock`. Elige otra carpeta de salida para repetir una corrida. Para evaluación externa indica `--dataset` y `--manifest` con archivos autorizados según el [contrato de datos](../ml/datasets/README.md). Utiliza una sola revisión del holdout por corrida planificada y conserva sus resultados sin reajustar sobre ellos.

## Datos, ajuste y evaluación

1. Validar encabezado, tipos, procedencia, tamaño, checksum y rótulos. Rechazar conflictos de etiquetas entre duplicados y agrupar antes de descartarlos para conservar sus relaciones. En URLs, unir dominio registrable, grupo declarado e identidad canónica. En mensajes, unir grupo declarado, identidad canónica y plantilla normalizada (URLs, correos y números se sustituyen por términos fijos).
2. Separar componentes por grupo con `StratifiedGroupKFold`, hasta siete pliegues. Buscar tres particiones con las dos clases y distribuciones próximas a 70/15/15 a partir únicamente de grupos, cantidades y etiquetas. Guardar los índices derivados y la semilla.
3. Ajustar TF-IDF de caracteres y el estimador en train. Para URL se comparan regresión logística, SVM lineal y Random Forest con características léxicas. Para mensajes se comparan regresión logística y SVM lineal con n-gramas de caracteres dentro de palabras. La lista de atributos es fija e independiente de fuente, grupo, etiqueta e identificadores.
4. Elegir por familia el hiperparámetro y umbral con F1 conservador en validación. Desempatar por cobertura, menor tasa de falsos positivos y menor distancia al umbral cero. Las configuraciones y modelos siguen un orden fijo. El ancho de abstención es fijo. Seleccionar el ganador antes de generar las predicciones del holdout. El test exporta matrices, métricas, cobertura y abstenciones por familia. N/D representa denominador cero.
5. Escribir `model.skops`, `model_card.json`, `model_card.sha256`, `partitions.json`, `metrics.csv` y `holdout_predictions.csv`. `model_card.json` contiene SHA-256 del conjunto, artefacto y datos de procedencia, versiones, comparación, fecha UTC y configuración. El identificador de versión incluye el hash del artefacto, que puede variar entre serializaciones de un mismo ajuste. Las comparaciones numéricas se reproducen con el mismo entorno y semilla.

## Aprovisionar modelos confiables

El despliegue base usa heurística. Para habilitar un modelo generado y revisado localmente, configura `IDENTITYSHIELD_URL_CARD_SHA256` y/o `IDENTITYSHIELD_MESSAGE_CARD_SHA256` con los SHA-256 aprobados de sus tarjetas. El directorio debe contener subcarpetas `url` y `message` según las tareas configuradas. En Compose configura `IDENTITYSHIELD_MODEL_BUNDLES` con la ruta relativa o absoluta de ese directorio y usa `docker compose -f compose.yaml -f compose.ml.yaml up -d --build`. En ejecución nativa se usa `IDENTITYSHIELD_MODELS_DIR`.

La API coteja el hash aprobado de la tarjeta, el del binario, el ámbito, las versiones y la estructura del pipeline. `skops` utiliza una lista fija que admite el tipo `sklearn.tree._tree.Tree` solo en Random Forest. El modelo se carga al inicio desde almacenamiento local. Versiones y huellas de los modelos utilizados se registran en PostgreSQL. Para un ensayo de fixtures activa explícitamente `IDENTITYSHIELD_ALLOW_FIXTURE_MODELS=1`. Las predicciones se identifican como de prueba y la decisión conserva el criterio heurístico. Los artefactos de evaluación pueden contener vocabulario ajustado. Consérvalos en almacenamiento local autorizado.

## Decisión y límites

La heurística explica el puntaje de 0 a 100. Un modelo autorizado que clasifica como phishing puede elevar una acción de **permitir** a **advertir**. Nunca reduce una acción existente. Para mensajes también se considera una advertencia elevada por un modelo de URL autorizado. Se muestran el modelo, su tipo de margen y los desacuerdos. Los márgenes se emplean como valores de decisión. Para textos con evidencia insuficiente o márgenes cercanos al umbral se informa abstención. Si el modelo falta o se rechaza, se informa el estado y continúa la heurística.

El modelo de URL usa esquema, origen normalizado y ruta como entrada textual. El bosque usa las características numéricas del motor, incluida longitud total y presencia de información de usuario, sin conservar esos textos. Query y fragmento quedan fuera de TF-IDF. El clasificador de mensajes normaliza Unicode y sustituye URLs, correos y números. El análisis se aplica a cadenas manuales. La cobertura de formatos, idiomas, campañas y prevalencias en un corpus independiente sigue pendiente.

Referencias consultadas el 2026-12-04. [Prevención de fuga de datos](https://scikit-learn.org/stable/common_pitfalls.html) · [Estratificación por grupos](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html) · [Persistencia de estimadores](https://scikit-learn.org/stable/model_persistence.html) · [skops](https://skops.readthedocs.io/en/stable/persistence.html).
