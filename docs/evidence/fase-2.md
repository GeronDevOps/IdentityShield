# Evidencia de fase 2 · RF02 y RF03

Fecha UTC 2026-12-04. Windows NT 10.0.26200 x64 con 12 procesadores lógicos. Entorno nativo con Python 3.12.16, scikit-learn 1.9.1, NumPy 2.5.5, SciPy 1.18.1, pandas 3.1.2, skops 0.16.0, PostgreSQL 17.12, Node 24.22.1, Playwright 1.65.2 y Chromium Headless 159.0.8154.6. Sin metadatos Git. Los modelos y artefactos de este hito provienen exclusivamente de fixtures sintéticas. La evaluación independiente queda pendiente de dos CSV autorizados con licencias y revisión de privacidad documentadas.

## Entrenamiento y selección

Ambas corridas usaron la semilla `1729` y `ml/configs/train.json`. Cada una recibió 32 filas y produjo 24 de entrenamiento, 4 de validación y 4 de test, con 12, 2 y 2 grupos respectivamente. La intersección entre particiones fue vacía. Se congeló la selección usando validación antes de calcular test. Las matrices, predicciones y particiones se conservan por tarea.

| Tarea | Candidatos | Selección con validación de fixture | Salida de la corrida |
|---|---|---|---|
| URL | Regresión logística, SVM lineal y Random Forest | Random Forest `url-479e0fe649c40429` | [Tarjeta](fase-2-ml/url/model_card.json) · [particiones](fase-2-ml/url/partitions.json) · [métricas](fase-2-ml/url/metrics.csv) · [12 predicciones](fase-2-ml/url/holdout_predictions.csv) |
| Mensajes | Regresión logística y SVM lineal | Regresión logística `message-c2b537305836e019` | [Tarjeta](fase-2-ml/message/model_card.json) · [particiones](fase-2-ml/message/partitions.json) · [métricas](fase-2-ml/message/metrics.csv) · [8 predicciones](fase-2-ml/message/holdout_predictions.csv) |

El número de predicciones corresponde a cuatro casos de test multiplicados por el número de candidatos de cada tarea. Los CSV registran matrices, métricas y cobertura. Los `N/D` corresponden a denominadores cero. Estos resultados comprueban que el pipeline y su exportación funcionan con el insumo de prueba.

## Comandos y criterios

| ID | Comando o procedimiento | Resultado observado |
|---|---|---|
| T03/T04 | `python -m ml.src.train --task url` y `--task message`, con paths, configuración y semilla del [manual ML](../ml.md), salida `ml/artifacts/phase2-verified/{url,message}` | Ambas corridas terminaron con código 0. Se generaron tarjetas, artefactos verificados, divisiones y exportaciones. |
| T03/T04/T05 | `python -m pytest -q ml/tests backend/tests/unit` con `PYTHONPATH=backend` | 69 aprobadas en 9,70 s, código 0. Se comprobó separación por grupos, TF-IDF ajustado solo sobre train, caso canónico conflictivo, coincidencia entre inferencia recargada y exportación, rechazo de artefacto alterado y comportamiento sin modelo. Las pruebas incluyen el límite de mensajes y la instrumentación de red. |
| T05/T14/T15 | `python scripts/verify_phase1_windows.py --postgres-bin .cache/postgresql/pgsql/bin --browser-cache .cache/browsers --ml-smoke-root ml/artifacts/phase2-verified` | Código 0. 77 pruebas de backend en 12,84 s y 2 de Chromium en 5,2 s. Después de reiniciar PostgreSQL quedaron 2 análisis, 2 eventos y 2 versiones de modelo vinculadas. |
| T04/T05/T15 | Mismo comando de verificación nativa sin `--ml-smoke-root` | Código 0. 77 pruebas de backend en 14,26 s y 2 de Chromium en 4,8 s. La interfaz indicó que aplicó la heurística porque no había modelo y recuperó el historial tras recargar. |
| RNF01/RNF06 | `ruff check --config backend/pyproject.toml backend ml scripts`, `python -m compileall -q backend/app backend/alembic ml/src scripts`, `python -m alembic upgrade head --sql`, `npm run lint`, `npm run build`, `docker-compose config --quiet` y `docker-compose -f compose.yaml -f compose.ml.yaml config --quiet` | Todos con código 0. Pendiente local ejecutar los contenedores con Docker Engine y Nginx. |

T05 incluyó un mensaje legítimo, otro sospechoso sin enlace, varias URLs, formato inválido, discrepancia de dominio, Unicode, cadena vacía y límites. PostgreSQL conservó un registro por mensaje, con la entrada original ausente. Chromium mostró el modelo de prueba, los orígenes como texto y el estado alterno cuando el modelo faltaba. Se interceptaron las peticiones a orígenes distintos de loopback y el test comprobó que la lista quedó vacía. En ambas ejecuciones nativas, `/health` respondió `200` con PostgreSQL detenido y `/ready` cambió de `503` a `200` tras el reinicio. Continúa la advertencia de importación de OpenTelemetry descrita en la bitácora.

## Capturas e integridad

- [Mensaje con dos URLs y predicción de prueba](fase-2-ml/T05_ML_2026-12-04.png). SHA-256 `70baea26c402b26cc3821133c49809f17fd08affd08df02da64023db224b4c5c`.
- [Mensaje con heurística y modelo ausente](fase-2-ml/T05_Fallback_2026-12-04.png). SHA-256 `1f327e6bed489381e43bd4bf0f03945fa00d38fe3b222b048f927bd175b22a28`.
- SHA-256 de `ml/configs/train.json`: `6a43eca1c220a9e2b2cf7febaf4cdefb7b19bc2ea8ccebd2aa2c7a2746c845c5`.
- SHA-256 de `ml/requirements.lock`: `75118a1f52aeb9aa5de52b76de2f11c9be69011a2a027980ffa29480370a2071`.
- SHA-256 de `0002_message_ml.py`: `4f2edf754210ca895f6abf8c395c5c5bbe55fad6e29e2cab8ca53e3add2e586a`.
- SHA-256 de `compose.ml.yaml`: `69523a26413fe73db2c0620470e04045ebdf75c3c338516ccf2fef9f5d353da5`.
- Los hashes de cada dataset y binario constan en las tarjetas. La aprobación usada en el ensayo está en los archivos [URL](fase-2-ml/url/model_card.sha256) y [mensaje](fase-2-ml/message/model_card.sha256).
