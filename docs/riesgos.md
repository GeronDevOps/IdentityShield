# Matriz de riesgos y alcance observado

Escala de 1 a 5 para probabilidad (P) e impacto (I), del menor al mayor. El producto P × I es una valoración argumentada. La columna posterior estima el riesgo después de validar los controles previstos.

| Riesgo | Activo | Inicial | Posterior estimado | Justificación |
|---|---|---|---|---|
| Engaño por enlace o mensaje | Identidad | 4 × 4 = 16 | 3 × 4 = 12 | Estimación condicionada a que la advertencia informe al usuario. El impacto de un engaño exitoso permanece alto. E1 externo está pendiente. |
| Navegación a destino de riesgo identificado | Usuario | 4 × 4 = 16 | 2 × 4 = 8 | E2 verificó la intervención de reglas previas sobre rutas acotadas. Una primera visita desconocida o un navegador sin protección conserva riesgo. |
| Uso de contraseña expuesta | Cuenta ficticia | 4 × 5 = 20 | 2 × 5 = 10 | E3 verificó el rechazo de ese método en B. La sesión y el dispositivo siguen siendo activos de impacto alto. |
| Sesión comprometida | Sesión | 3 × 4 = 12 | 2 × 4 = 8 | Caducidad y revocación acotan la ventana de uso. El intervalo anterior a la revocación conserva impacto. |
| Falso positivo | Disponibilidad | 3 × 3 = 9 | 2 × 3 = 6 | Estimación para el catálogo local acotado. La ruta legítima se permitió en ambos escenarios de E2. Falta medir diversidad externa. |
| Filtración de registros | Privacidad | 3 × 4 = 12 | 2 × 3 = 6 | El control de roles reduce exposición y la redacción disminuye el contenido personalizable que se conserva. Persiste el riesgo de acceso privilegiado. |
| Manipulación de modelos | Decisión | 3 × 4 = 12 | 2 × 4 = 8 | Procedencia y checksum reducen sustitución accidental. Persiste el riesgo de aprobar un origen indebido o de sesgos de los datos. |

Las puntuaciones son estimaciones cualitativas y no se derivan de porcentajes experimentales. [Alcance y resultados observados](evidence/fase-6.md).
