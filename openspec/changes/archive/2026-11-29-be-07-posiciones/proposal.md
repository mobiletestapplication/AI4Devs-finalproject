# Proposal

## Why

Tras BE-01b la cartera se importa y se guarda, y tras BE-02 hay precios diarios en caché, pero ningún endpoint los une: no se puede consultar qué posiciones hay ni cuánto ganan o pierden. FE-01 (la Watchlist) necesita ese endpoint, y el resumen (BE-08) y la TWR (BE-03) reutilizan el mismo cálculo por posición.

Cubre el **ticket BE-07** (backlog de la sección 6 del readme) de la Entrega 2, feature **F1** e historia **HU-1**. Es solo backend: la tabla de la Watchlist llega con FE-01, como estaba planificado.

## What Changes

- **`GET /api/cartera/posiciones`** responde `200` con una entrada por posición de la cartera vigente, en el orden de las filas del fichero. Cada entrada lleva:
  - ticker, estado, cantidad, fecha y precio de compra, y fecha y precio de venta si existen;
  - precio de referencia con su fecha;
  - días de tenencia;
  - rendimiento total en USD y en %;
  - tipo de plusvalía (`Short-Term` o `Long-Term`);
  - un motivo cuando falta el precio.

  Sin cartera, responde `200` con una lista vacía.
- **Precio de referencia:**
  - en las abiertas, el último cierre diario sin ajustar de la caché (vía el servicio de datos de mercado de BE-02), nunca intradía;
  - en las cerradas, el precio de venta con su fecha.
- **Degradación por posición:** sin cotización de un ticker, o con el proveedor caído y sin caché, la posición abierta va con precio de referencia y rendimiento vacíos y el motivo, y el resto con normalidad. Este endpoint nunca responde `503`.
- **Dominio puro `posiciones`:** rendimiento en `Decimal`, días de tenencia y clasificación Short-Term/Long-Term con el aniversario del 29 de febrero, reutilizable por BE-08 y BE-03.
- **`RepositorioCartera.posiciones_vigentes()`** para leer la cartera vigente.
- **Tests por escenario** de los 21 pendientes que la lista asigna a BE-07, incluidos los dos aplazados desde BE-01b y los cinco de datos del proveedor como entrada no confiable.

## Capabilities

### New Capabilities
_Ninguna._

### Modified Capabilities
_Ninguna._ Los requisitos y escenarios que implementa este ticket ya están en `importacion-cartera` (consulta de posiciones, precio de referencia, rendimiento total, clasificación de la plusvalía, sustitución y cantidades fraccionarias) y en `seguridad-api` (datos del proveedor de mercado y consultas sin límite). Por eso el change declara `skip_specs: true`.

## Fuera de alcance

- **La tabla Watchlist en pantalla** (FE-01): ordenación, filtro, colores y tooltip del motivo.
- **El resumen de la cartera, las ganancias por año y la fecha de los datos de mercado** (BE-08), que reutilizarán el cálculo por posición de este ticket.
- **La TWR y sus series** (BE-03).
- **Filtros, ordenación o paginación en la API:** la Watchlist ordena y filtra en el cliente.
- **Ajustar las posiciones del XLSX por splits** (limitación de la sección 1.2).

## Impact

- **Código nuevo:**
  - `backend/app/domain/posiciones.py`;
  - `backend/app/application/consultar_posiciones.py`;
  - tests unitarios del dominio y del caso de uso, y de integración de la ruta.
- **Código modificado:**
  - `backend/app/api/routers/cartera.py`, con la ruta y su esquema de respuesta;
  - `backend/app/application/puertos.py` y `backend/app/infrastructure/db/repositorio_cartera.py`, con la lectura de la cartera vigente;
  - `backend/app/domain/modelos.py`, con `PosicionValorada`;
  - `backend/tests/escenarios_pendientes.toml`, sin el bloque `[BE-07]`.
- **API:** aparece `GET /api/cartera/posiciones` en el OpenAPI, con un ejemplo de respuesta.
- **Dependencias:** ninguna nueva.
- **readme:**
  - sección 4: ejemplo de respuesta de `GET /cartera/posiciones`;
  - sección 2.6: tests de integración de la ruta;
  - sección 6: fila BE-07.
