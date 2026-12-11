# Resultados experimentales

Protocolo `phase6-v1`.

E1 externo (url): **N/D**. Pendiente una corrida con corpus autorizado.

E1 externo (message): **N/D**. Pendiente una corrida con corpus autorizado.

## E1-url-fixture · fixture

Observaciones de origen en `raw-E1-url-fixture.json`.

| Variante | n | VP | FN | FP | VN | Abstenciones + / − | Cobertura | Sensibilidad conservadora | F1 | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| heuristic | 4 | 2 | 0 | 0 | 2 | 0 / 0 | 100.00 % | 100.00 % | 1.00 | 0.33 / 0.49 |
| ml | 4 | 2 | 0 | 0 | 2 | 0 / 0 | 100.00 % | 100.00 % | 1.00 | 14.28 / 20.53 |
| hybrid | 4 | 2 | 0 | 0 | 2 | 0 / 0 | 100.00 % | 100.00 % | 1.00 | 16.16 / 20.03 |

Ejecución funcional con datos sintéticos. La política operativa conserva sus restricciones para modelos fixture.

## E1-message-fixture · fixture

Observaciones de origen en `raw-E1-message-fixture.json`.

| Variante | n | VP | FN | FP | VN | Abstenciones + / − | Cobertura | Sensibilidad conservadora | F1 | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| heuristic | 4 | 0 | 2 | 0 | 2 | 0 / 0 | 100.00 % | 0.00 % | 0.00 | 0.16 / 0.35 |
| ml | 4 | 2 | 0 | 0 | 2 | 0 / 0 | 100.00 % | 100.00 % | 1.00 | 2.54 / 8.24 |
| hybrid | 4 | 0 | 2 | 0 | 2 | 0 / 0 | 100.00 % | 0.00 % | 0.00 | 2.35 / 3.28 |

Ejecución funcional con datos sintéticos. La política operativa conserva sus restricciones para modelos fixture.

## E2-lab · lab

Observaciones de origen en `raw-E2-lab.json`.

| Modo | Ruta | Bloqueos confirmados / intentos | Tasa | Advertencias | No confirmados | p50 / p95 ms |
|---|---|---:|---:|---:|---:|---:|
| A | riesgo | 0 / 10 | 0.00 % | 0 | 0 | 56.94 / 78.27 |
| A | legitimo | 0 / 10 | 0.00 % | 0 | 0 | 62.02 / 80.65 |
| B | riesgo | 10 / 10 | 100.00 % | 10 | 0 | 56.17 / 90.42 |
| B | legitimo | 0 / 10 | 0.00 % | 0 | 0 | 59.78 / 85.57 |

Las repeticiones comparten las mismas rutas y equipo. La diferencia pareada B menos A se guarda en métricas JSON.

## E3-lab · lab

Observaciones de origen en `raw-E3-lab.json`.

| Control | Resultado medido | Casos / intentos | Tasa |
|---|---|---:|---:|
| password-A | Acceso concedido | 3 / 3 | 100.00 % |
| password-B | Acceso concedido | 0 / 3 | 0.00 % |
| passkey-B | accepted | 3 / 3 | 100.00 % |
| origin-B | browser-denied | 3 / 3 | 100.00 % |
| revoked-B | denied | 3 / 3 | 100.00 % |

Diferencia A menos B: **100.00** puntos porcentuales. Reducción relativa: **100.00 %**.

## Latencia local de URL

5 calentamientos y 100 intentos secuenciales. Cliente p50/p95 de 20.14/25.65 ms. Motor p50/p95 de 2.34/3.04 ms. Fallos observados: 0.

Proceso API: 54.18 % de un núcleo en promedio y 232.75 MiB de memoria residente máxima observada en 16 muestras de la ventana.

## Alcance y riesgo residual

E1 mide decisiones estáticas de clasificación. E2 mide una regla previa sobre rutas conocidas del laboratorio. E3 mide repetición del mismo acceso con cuentas separadas y un autenticador virtual. Persisten el riesgo de destinos nuevos, dispositivo o sesión comprometidos y recuperación insegura. Los tamaños y el entorno del laboratorio limitan la extrapolación.
