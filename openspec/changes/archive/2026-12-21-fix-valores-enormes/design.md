## Context

`Decimal.quantize` lanza `InvalidOperation` cuando el resultado necesita más dígitos que la precisión del contexto (28 por defecto): con 6 decimales, a partir de unas 22 cifras enteras. En `importacion.py` (cantidad y `_precio`) y en `mercado.a_decimal` la cuantización se hace antes de comprobar el máximo de 10^12, así que los valores más grandes que ese máximo nunca llegan a la comprobación. Se reprodujo con `Decimal("1E+25")` y `a_decimal(1e25)`.

## Goals / Non-Goals

**Goals:** rechazar o descartar cualquier valor finito igual o superior a 10^12 sin excepción, y que lo observable sea lo que dicen los dos escenarios.

**Non-Goals:** cambiar el límite de 10^12, validar otros defectos de la revisión (límite de frecuencia, stop-loss, drawdown, temporizador) o tocar el frontend.

## Decisions

- **Comprobar el máximo antes de cuantizar.** Se compara el valor original con `VALOR_MAXIMO` o `PRECIO_MAXIMO`. No se amplía la precisión del contexto, que movería el problema a valores aún mayores.
- **Un único criterio de «finito y grande».** En el XLSX, un valor no finito ya lo descarta el adaptador; en el proveedor, `a_decimal` ya devuelve `None` para `Decimal` no finito. Solo se añade la comparación con el máximo antes de `quantize`.
- **En el proveedor, devolver `None`.** `a_decimal` devuelve `None` y `_motivo_de_precios` lo clasifica hoy como «precio no numérico». Para que el motivo registrado sea «precio fuera de rango», `a_decimal` devuelve el valor sin cuantizar cuando es enorme y `_motivo_de_precios` lo compara con `PRECIO_MAXIMO`. Se ajusta ahí, sin cambiar el tipo de retorno.

## Risks / Trade-offs

- Un valor entre 10^12 y 10^22 ya se rechazaba correctamente; el cambio no altera su mensaje ni su código.
- El registro del descarte sigue sin incluir el valor recibido, según la spec.
