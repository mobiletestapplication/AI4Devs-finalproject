## Why

La revisión final de código encontró que un número muy grande hace fallar el cálculo con una excepción no controlada en lugar de rechazarse como dato no válido. Una celda del XLSX con `1E+25` provoca un `500` en vez del `422` por fila, y un precio del proveedor de mercado igual de grande rompe la petición entera en vez de descartar esa barra. Las dos entradas son no confiables según la spec `seguridad-api`.

## What Changes

- Una cantidad o un precio del XLSX igual o superior a 1.000.000.000.000 se rechaza con `422` y su fila, con independencia de su magnitud. Hoy solo se rechaza si cabe en la precisión del cálculo.
- Una barra del proveedor con un precio igual o superior a ese máximo se descarta como las demás barras no válidas, sin lanzar excepción.
- Backend, sin cambios de frontend, de API ni de alcance del MVP. El límite de 10^12 ya existe en el código; la spec lo recoge por primera vez.

## Capabilities

### New Capabilities

### Modified Capabilities
- `importacion-cartera`: nuevo requisito «Importes máximos admitidos» con dos escenarios (cantidad y precio de compra enormes).
- `seguridad-api`: el requisito «Datos del proveedor de mercado como entrada no confiable» añade los precios enormes a los descartes y un escenario nuevo, «Precio enorme».

## Impact

- `backend/app/domain/importacion.py` y `backend/app/domain/mercado.py`.
- Tests unitarios nuevos y, para el 422 por HTTP, uno de integración; la trazabilidad pasa a exigirlos.
- Readme: se retiran estos dos defectos de las limitaciones conocidas cuando estén arreglados.
