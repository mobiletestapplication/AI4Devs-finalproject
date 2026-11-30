# Proposal

## Why

F1 a F5 trabajan sobre precios diarios: la Watchlist valora al último cierre, la TWR encadena cierres sin ajustar, y los indicadores, el backtest y las recomendaciones usan el OHLC ajustado por splits. Hoy el backend solo tiene el validador de barras de SEC-01 y las tablas `PRECIO_DIARIO` y `COBERTURA_PRECIO` de DB-01, vacías: no hay proveedor que consultar ni servicio que llene y lea la caché. BE-07, BE-03 y BE-04 dependen de este ticket.

Cubre el **ticket BE-02** (backlog de la sección 6 del readme) de la Entrega 2. Es infraestructura común de las features **F1-F5** y de las historias **HU-1 a HU-5**; no tiene un endpoint propio.

## What Changes

- **Puerto `ProveedorPrecios`** (sección 2.2 del readme), con dos adaptadores:
  - **yfinance** con `auto_adjust=False`, todos los tickers en una llamada, timeout de 10 s, 2 reintentos con espera creciente solo ante límite de peticiones o error del servidor, y 60 s sin volver a llamar tras un fallo;
  - **proveedor de ficheros**: CSV en `app/recursos/precios-demo/` para los tests y la demo sin conexión, con series deterministas cuyos cierres coinciden con los precios de compra y venta del XLSX de la cartera (hoy, el seed) en esas fechas, más `SPY`. Fuera de la demo, todos los precios salen del proveedor real.

  Los dos devuelven por ticker el OHLC tal como lo da la fuente, el tipo de ajuste y los eventos de split. Clasifican los errores en `ProveedorNoDisponible` y `TickerSinDatos`, traducen los símbolos (`BRK.B` ↔ `BRK-B`) y convierten los precios a `Decimal` con 6 decimales. Se elige uno con `PROVEEDOR_PRECIOS`; no hay respaldo automático.
- **Normalización pura a dos series** en el dominio: OHLC ajustado por splits y cierre sin ajustar, `cierre_sin_ajustar = cierre × F(fecha)` (sección 3.2). Después, cada barra pasa por el validador de SEC-01.
- **Puerto `CachePrecios`** sobre `PRECIO_DIARIO` y `COBERTURA_PRECIO`:
  - upsert de las filas y la cobertura de cada ticker en la misma transacción;
  - invalidación por split en una sola transacción (borrar, insertar, `ultimo_split`), sin lecturas con precios mezclados;
  - lectura en una sola consulta por rango;
  - bloqueo consultivo por ticker para no descargar dos veces.
- **Servicio de datos de mercado** (caso de uso en `application/`), con funciones puras de dominio donde se puede:
  - rango con calentamiento: primera compra menos las sesiones necesarias × 1,5 (300 días con 200 sesiones);
  - calendario de sesiones como unión de las fechas de los tickers de la cartera, con los huecos rellenados con el cierre anterior;
  - cobertura y refresco: solo lo que falta por cada extremo, y desde `hasta` cuando la cobertura tiene más de 6 horas;
  - sin barra del día en curso antes de las 16:15 ET;
  - invalidación por split;
  - caché desactualizada: si el proveedor falla y la caché cubre el rango, se usa; si no lo cubre, se lanza `ProveedorNoDisponible`.
- **`Reloj`** amplía su contrato con `ahora()` (instante en Nueva York), que necesitan las 16:15 ET y las 6 horas.
- **Errores de dominio** `ProveedorNoDisponible` (→ `503` con `Retry-After`) y `TickersSinHistorico` (→ `422` con los tickers), traducidos en el manejador único. Los endpoints que los usan llegan con BE-07, BE-03 y BE-04.
- **Dependencia de producción:** `yfinance`.

## Capabilities

### New Capabilities
_Ninguna._

### Modified Capabilities
_Ninguna._ El comportamiento observable (precio de referencia, `503` con la caché insuficiente, datos desactualizados, fecha de la sesión usada) ya está especificado en `importacion-cartera`, `rentabilidad-twr`, `estrategias-indicador`, `backtesting`, `operaciones-recomendadas` y `seguridad-api`, y se prueba por HTTP en los tickets de los endpoints. La lista de pendientes no asigna ningún escenario a BE-02, así que el change declara `skip_specs: true`. Sus tests son unitarios, de contrato y de integración de los casos de arquitectura de la sección 2.6, sin marca de escenario.

## Fuera de alcance

- **Endpoints que leen precios:** `GET /api/cartera/posiciones` (BE-07), TWR (BE-03), señales e histórico (BE-04), backtest (BE-05), recomendaciones (BE-06) y resumen (BE-08). Ellos prueban por HTTP los escenarios de "Datos del proveedor de mercado como entrada no confiable", el `503` y el `422` de tickers sin histórico.
- **El aviso "Datos desactualizados" de más de 5 días** y la fecha de los datos de mercado en el resumen (BE-08). BE-02 solo devuelve la fecha de la última sesión y el instante de actualización.
- **El número de sesiones que necesita cada estrategia** (BE-04). El servicio recibe ese número como parámetro.
- **Un calendario bursátil oficial, cotizaciones intradía y un respaldo automático en otro proveedor.**
- **Ajustar las posiciones del XLSX por splits** (limitación de la sección 1.2).
- **Dividendos:** no se usa la columna `Adj Close`.

## Impact

- **Código nuevo:**
  - `backend/app/adapters/precios/yfinance.py` y `backend/app/adapters/precios/ficheros.py`;
  - `backend/app/application/mercado.py`, el servicio de datos de mercado;
  - `backend/app/infrastructure/db/cache_precios.py`;
  - `backend/app/recursos/precios-demo/*.csv` y el script que los genera;
  - tests unitarios, de contrato (la misma batería contra el proveedor de ficheros y, con `pytest -m red`, contra yfinance) y de integración con Testcontainers.
- **Código modificado:**
  - `backend/app/domain/mercado.py`, con la normalización, el rango, el calendario, la barra del día y la planificación de descargas;
  - `backend/app/domain/modelos.py` y `backend/app/domain/errores.py`;
  - `backend/app/application/puertos.py`, con `ProveedorPrecios`, `CachePrecios` y `Reloj.ahora()`;
  - `backend/app/adapters/reloj.py`, `backend/app/api/dependencias.py`, `backend/app/api/errores.py` y `backend/app/main.py`, donde se crea el proveedor una sola vez por proceso;
  - `backend/pyproject.toml`, con la marca `red` y la dependencia.
- **Dependencias de producción:** `yfinance` (y las suyas, con `uv.lock`).
- **API:** ninguna ruta nueva; el manejador de errores traduce `ProveedorNoDisponible` y `TickersSinHistorico`.
- **readme:**
  - sección 2.2: contrato del puerto y servicio, con los detalles de implementación;
  - sección 2.6: tests de contrato y de integración;
  - sección 3.2: atomicidad de la caché.
