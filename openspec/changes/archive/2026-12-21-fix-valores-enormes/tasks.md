## 1. Importación (spec `importacion-cartera`)

- [x] 1.1 Escribir antes los tests de «Importes máximos admitidos» (cantidad y precio de compra de 1E+25) y ver que fallan por `InvalidOperation`.
- [x] 1.2 En `backend/app/domain/importacion.py`, comprobar `>= VALOR_MAXIMO` antes de `quantize` en la cantidad y en `_precio`.
- [x] 1.3 Test de integración que sube un XLSX con `1E+25` y espera `422` con la fila, sin modificar la cartera anterior.

## 2. Proveedor de mercado (spec `seguridad-api`)

- [x] 2.1 Escribir antes el test de «Precio enorme» (cierre 1E+25) y ver que falla.
- [x] 2.2 En `backend/app/domain/mercado.py`, no cuantizar un valor igual o superior a `PRECIO_MAXIMO` y clasificarlo como «precio fuera de rango».
- [x] 2.3 Test de integración de `GET /api/cartera/posiciones` con el cierre enorme: `200` y precio de referencia de la barra anterior.

## 3. Cierre

- [x] 3.1 `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports && uv run pytest --cov=app` y el script de trazabilidad en verde.
- [x] 3.2 `openspec validate --specs --strict` y `openspec validate fix-valores-enormes --strict`.
- [x] 3.3 Retirar el #1 y el #2 de las limitaciones conocidas del readme y marcar el arreglo en la revisión final.
