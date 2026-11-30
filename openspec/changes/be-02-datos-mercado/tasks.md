# Tasks

Ticket BE-02 (backlog de la sección 6, Entrega 2), infraestructura común de F1-F5 y de las historias HU-1 a HU-5. M1-M12 remiten a design.md. Todas las tareas cumplen la Definition of Done común de la sección 6 del readme.

El change declara `skip_specs: true`, y la lista de pendientes no le asigna ningún escenario. Por eso sus tests no llevan la marca `escenario` y no cambian `escenarios_pendientes.toml`. Los escenarios HTTP que dependen de estos datos los citan BE-07, BE-03 y BE-04.

## 1. Dependencias y configuración (HU-1..5)

- [x] 1.1 Añadir a `backend/pyproject.toml`:
  - `yfinance` y `pandas` como dependencias de producción, y `pandas-stubs` en `dev`;
  - un override de mypy con `ignore_missing_imports` para `yfinance`;
  - la marca `red` ("llama al proveedor real; solo con `pytest -m red`") y `-m "not red"` en `addopts`;
  - `yfinance` y `pandas` en los módulos prohibidos del contrato "El dominio es puro" de import-linter (el dominio de BE-02 no usa pandas).

  Regenerar `uv.lock`. Verificar:
  - `uv sync --frozen` instala sin errores;
  - `uv run lint-imports` en verde;
  - `uv run pytest --collect-only -m red` no recoge nada todavía.

## 2. Dominio: funciones puras de mercado (HU-1..5)

- [x] 2.1 Añadir a `app/domain/modelos.py` los tipos `Split(fecha, proporcion)`, `RespuestaTicker(filas, ajuste, splits)`, `Cobertura(ticker, desde, hasta, actualizado_en, ultimo_split)`, `Plan` y `DatosMercado` (M1, M2, M6), y a `app/domain/errores.py` `ProveedorNoDisponible(motivo, reintentar_en)` y `TickersSinHistorico(tickers)` (M10). Verificar con mypy en verde y con tests unitarios:
  - los motivos son fijos;
  - `TickersSinHistorico` ordena los tickers.
- [x] 2.2 Implementar `normalizar(respuesta)` en `app/domain/mercado.py` (M3). Verificar con tests unitarios:
  - 10:1 el 2024-06-10: 120,00 el 2024-06-07 → `cierre_sin_ajustar` 1.200,00, y el 2024-06-10 las dos series coinciden;
  - 2:1 el 2023-01-03 y 10:1 el 2024-06-10 → `F(2022-12-30) = 20`;
  - contrasplit 1:10 → `F = 0,1`;
  - con `ajuste = "ninguno"`, 1.200,00 el 2024-06-07 → OHLC ajustado 120,00;
  - 100 con 3:1 → 33,333333 (`ROUND_HALF_UP`);
  - un precio `None` o negativo pasa sin tocar, y `validar_barras` lo descarta después;
  - sin splits, las dos series coinciden.
- [x] 2.3 Implementar `rango_con_calentamiento(primera_compra, sesiones, hasta)` (M4) y `ultima_fecha_cerrada(ahora)` (M5). Verificar con tests unitarios:
  - 200 sesiones con la compra el 2024-03-15 → `desde` 2023-05-20;
  - 0 sesiones → la fecha de compra;
  - 13 sesiones → ⌈19,5⌉ = 20 días;
  - 2025-03-07 16:14 ET → 2025-03-06, y 16:15 ET → 2025-03-07;
  - un `ahora` en UTC se convierte antes a Nueva York (21:14 UTC del 2025-03-07 → 16:14 ET → 2025-03-06).
- [x] 2.4 Implementar `planificar(coberturas, desde, hasta, ahora)` y `necesita_recarga_por_split(cobertura, splits)` (M6). Verificar con tests unitarios:
  - sin cobertura → recarga completa;
  - `desde` anterior a `cobertura.desde` → recarga completa;
  - cobertura fresca hasta la última fecha cerrada → nada;
  - `hasta` atrasado con la cobertura actualizada hace 1 h → refresco desde `cobertura.hasta`;
  - actualizada a las 10:00, a las 15:59 → nada, a las 16:00 (exactamente 6 h) → nada, y a las 16:01 → refresco;
  - refrescos con `hasta` distintos → un lote desde el más antiguo;
  - split posterior a `ultimo_split` → recarga, igual o anterior → no, y cualquier split con `ultimo_split` nulo → recarga.
- [x] 2.5 Implementar `calendario(series)` y `alinear(serie, calendario)` (M9). Verificar con tests unitarios:
  - `AAPL` 03-03, 03-04 y 03-05, y `MSFT` 03-03 y 03-05 → calendario de 3 fechas, y `MSFT` del 03-04 rellenada con el cierre del 03-03;
  - antes de la primera barra de un ticker no hay valor;
  - series vacías → calendario vacío.

  Verificar también una cobertura del 100 % de `app/domain/mercado.py` (`pytest --cov=app.domain.mercado`).

## 3. Adaptadores del proveedor de precios (HU-1..5)

- [x] 3.1 Añadir `ProveedorPrecios` a `app/application/puertos.py` y `ahora()` a `Reloj` y `RelojNuevaYork` (M2, M5). Verificar:
  - un test unitario de que `ahora()` tiene zona `America/New_York`;
  - los relojes fijos de los tests existentes implementan `ahora()`, y mypy queda en verde.
- [x] 3.2 Crear `app/scripts/generar_precios_demo.py`, con las anclas tomadas de las posiciones del seed o de un XLSX con `--xlsx` (M11). Generar `app/recursos/precios-demo/` con `AAPL.csv`, `MSFT.csv`, `NVDA.csv`, `SPY.csv`, un `splits.csv` con solo la cabecera y un `README.md` que indica que los datos son sintéticos y están anclados al XLSX. Crear también `tests/fixtures/precios/`, con `NVDA` y su split 10:1 el 2024-06-10 para los tests. Verificar con tests unitarios:
  - el cierre de `AAPL` el 2024-03-15 es 172,50;
  - el de `MSFT` el 2024-01-10 es 380,00 y el 2024-12-20 es 435,00;
  - el de `NVDA` el 2024-06-03 es 120,25;
  - un ancla en sábado se desplaza al lunes;
  - `maximo ≥ minimo` y precios > 0 en todas las filas;
  - ejecutar el script dos veces produce ficheros idénticos (`git diff --exit-code`).
- [x] 3.3 Implementar `app/adapters/precios/ficheros.py` (`ProveedorFicheros`, M2), con la traducción de símbolos y la comprobación de la ruta. Verificar con la batería de contrato de 3.5 y con tests:
  - ticker sin fichero → `filas` vacías;
  - CSV malformado → `ProveedorNoDisponible` con el motivo "respuesta no válida";
  - un ticker cuya ruta resuelta sale del directorio se rechaza.
- [x] 3.4 Implementar `app/adapters/precios/yfinance.py` (`ProveedorYfinance`, M2), con `yf.download` inyectable, espera y reloj monotónico inyectables, y el logger `yfinance` silenciado. Verificar con tests unitarios sobre un doble de `yf.download`:
  - un `DataFrame` multi-ticker se convierte a `RespuestaTicker` con `Decimal` de 6 decimales, `ajuste = "splits"` y los splits de `Stock Splits`;
  - `BRK.B` se pide como `BRK-B` y vuelve como `BRK.B`;
  - un ticker sin filas da `filas` vacías y los demás se devuelven;
  - límite de peticiones dos veces y después éxito → 3 llamadas y esperas de 1 s y 2 s;
  - error del servidor tres veces → `ProveedorNoDisponible("error del servidor")`;
  - timeout → sin reintentos;
  - una llamada en los 60 s siguientes a un fallo no invoca `yf.download` y lleva `reintentar_en` con los segundos que faltan;
  - a los 61 s vuelve a llamar;
  - un mensaje de error `<script>alert(1)</script> limit exceeded` no aparece en el motivo ni en el log capturado.
- [x] 3.5 Crear `tests/contract/test_proveedor_precios.py`, con una sola batería parametrizada por adaptador (M12):
  - rango filtrado e inclusivo;
  - precios `Decimal` con 6 decimales;
  - `BRK.B` ↔ `BRK-B`;
  - ticker sin datos;
  - split 10:1 de `NVDA` el 2024-06-10, que tras `normalizar` da las dos series coherentes (cierre sin ajustar del 2024-06-07 ≈ 10 × el ajustado).

  El caso de yfinance lleva la marca `red`. Verificar:
  - `uv run pytest tests/contract` en verde sin red;
  - `uv run pytest -m red tests/contract` en verde con conexión, ejecutado una vez a mano y anotado en el PR.

## 4. Caché en PostgreSQL (HU-1..5)

- [x] 4.1 Añadir `CachePrecios` a `app/application/puertos.py` e implementar `app/infrastructure/db/cache_precios.py` (`CachePreciosSql`: `en_exclusiva`, `coberturas`, `refrescar`, `recargar` y `leer`, M7). Verificar con tests de integración en Testcontainers:
  - `refrescar` dos veces la misma fecha deja una fila con el último valor y actualiza `hasta` y `actualizado_en`;
  - `recargar` borra las filas del ticker fuera del histórico nuevo y fija `ultimo_split`;
  - `leer` devuelve solo el rango pedido, ordenado, y con `Decimal`;
  - un error forzado a mitad de `refrescar` no deja filas ni cobertura;
  - una recarga sin filas guarda la cobertura.
- [x] 4.2 Test de integración de la **invalidación sin lecturas mezcladas**, con `COMMIT` reales en una base de datos propia del contenedor: un hilo lee `NVDA` en bucle mientras otro hace `recargar` con la base de precios ajustada nueva. Verificar que cada lectura es toda de la base anterior (cierres ≈ 1.200) o toda de la nueva (≈ 120), en al menos 50 lecturas.
- [x] 4.3 Test de integración del **bloqueo por ticker:** dos hilos entran en `en_exclusiva(["AAPL"])` y el segundo espera a que el primero confirme. Verificar con los instantes registrados, y que `en_exclusiva(["MSFT", "AAPL"])` y `en_exclusiva(["AAPL", "MSFT"])` simultáneos no se interbloquean.

## 5. Servicio de datos de mercado y traducción HTTP (HU-1..5)

- [x] 5.1 Implementar `app/application/mercado.py` (`ServicioMercado.obtener`, M1 y M8), que orquesta el rango, la exclusiva, el plan, el proveedor, `normalizar`, `validar_barras` con `registrar_descartes`, el descarte de la barra del día, la escritura y la lectura. Verificar con tests unitarios con un proveedor falso que cuenta llamadas, una caché en memoria y un reloj fijo:
  - caché vacía → una llamada y `DatosMercado` con las dos series;
  - segunda petición en 6 h → ninguna llamada;
  - refresco con un split nuevo → recarga completa del ticker;
  - una barra con cierre −5 se descarta y se registra;
  - un ticker sin filas aparece en `sin_historico`;
  - `ultima_sesion` y `actualizado_en` son correctos;
  - proveedor caído con la caché cubriendo el rango → `desactualizada = True` y las barras de la caché;
  - proveedor caído sin cobertura de algún ticker → `ProveedorNoDisponible` con `reintentar_en`.
- [x] 5.2 Traducir en `app/api/errores.py` `ProveedorNoDisponible` a `503` con `Retry-After` y `reintentar_en`, y `TickersSinHistorico` a `422` con `tickers` (M10). Componer en `crear_app` el proveedor según `PROVEEDOR_PRECIOS` (`app.state.proveedor`), y en `api/dependencias.py` `obtener_servicio_mercado` (M11). Verificar con tests de integración sobre rutas registradas solo en el test:
  - `503` en `problem+json` con `Retry-After: 42`, `reintentar_en` 42 y sin texto del proveedor;
  - `422` con `tickers: ["XYZ"]`;
  - `PROVEEDOR_PRECIOS=ficheros` crea `ProveedorFicheros` y `yfinance` crea `ProveedorYfinance`.
- [x] 5.3 Tests de integración del servicio con `CachePreciosSql` en Testcontainers y el proveedor de ficheros envuelto en un contador (casos de arquitectura de la sección 2.6). Verificar:
  - **la caché evita una segunda llamada al proveedor:** dos `obtener` seguidos → 1 llamada;
  - **la barra del día en curso no se guarda:** a las 16:14 ET del 2025-03-07 no hay fila del 03-07 en `PRECIO_DIARIO` y `hasta` es el 03-06; a las 16:30, una nueva petición la guarda;
  - **proveedor caído:** con la caché cubriendo el rango aunque tenga 3 días, se devuelven datos con `desactualizada`; sin cobertura, se lanza `ProveedorNoDisponible`;
  - **dos peticiones simultáneas** hacen una sola llamada al proveedor;
  - **ampliación hacia atrás:** una segunda petición con un `desde` anterior hace una recarga completa y deja `cobertura.desde` en el nuevo `desde`.

## 6. Calidad, CI y documentación (HU-1..5)

- [x] 6.1 Actualizar el readme:
  - **Sección 2.2:** la cobertura amplía hacia atrás con una recarga completa del ticker (M6), un ticker sin filas no es una excepción (M2), y `Reloj.ahora()`;
  - **Sección 2.3:** `application/mercado.py`, `infrastructure/db/cache_precios.py`, `adapters/precios/` y `app/scripts/generar_precios_demo.py`;
  - **Sección 2.6:** la batería de contrato y los tests de integración del servicio y de la caché;
  - **Sección 3.2:** el bloqueo en orden alfabético con `hashtext`.

  Verificar que el readme no contradice las specs y con `openspec validate be-02-datos-mercado --strict`.
- [x] 6.2 Verificar la calidad completa en verde:
  - ruff, format, mypy e import-linter;
  - `pytest --cov=app --cov-fail-under=85` y cobertura de `app/domain` ≥ 95 %;
  - bandit;
  - pip-audit, incluida la cadena de `yfinance`;
  - trazabilidad (`uv run python tests/trazabilidad.py`) sin cambios en los pendientes.
- [x] 6.3 Con `PROVEEDOR_PRECIOS=ficheros` en `docker compose -f compose.yaml up -d --build`, comprobar que la API arranca. Comprobar también, desde `docker compose exec api`, que un script de una línea que llama a `ServicioMercado.obtener(["AAPL"], ...)` llena `PRECIO_DIARIO` y `COBERTURA_PRECIO`, y que una segunda llamada no escribe nada nuevo (`obtenido_en` sin cambios).
- [ ] 6.4 Hacer commit, subir la rama y comprobar con `gh run view` que el CI queda en verde en GitHub, sin ejecutar los tests `red`.

## Workflow follow-up

- Archivar el change con `/opsx:archive be-02-datos-mercado` cuando el PR esté revisado, comprobando antes que el readme no contradice las specs.
