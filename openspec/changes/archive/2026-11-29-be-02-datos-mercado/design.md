# Design

## Context

Ver proposal.md (Why). Estado de partida (OPS-01 a BE-01b):
- **Esquema (DB-01):** `PRECIO_DIARIO` (PK `ticker, fecha`; OHLC ajustado, `cierre_sin_ajustar`, `fuente`, `obtenido_en`) y `COBERTURA_PRECIO` (PK `ticker`; `desde`, `hasta`, `actualizado_en`, `ultimo_split`), con sus CHECK y modelos ORM, vacías.
- **SEC-01:** `domain/mercado.py` con `validar_barras(ticker, filas, hoy)` y `a_decimal(valor)`, la frontera de confianza de los datos del proveedor; `registrar_descartes` en `infrastructure/registro.py`; errores en `problem+json` sin eco.
- **BE-01b:** puerto `Reloj` con `hoy()` y `RelojNuevaYork`; composición por dependencias de FastAPI con `app.state.fabrica`; `Ajustes.proveedor_precios` ya admite `yfinance | ficheros`.
- **Fijado por el readme:**
  - sección 2.2: contrato del puerto `ProveedorPrecios` (errores clasificados, `BRK.B` ↔ `BRK-B`, `Decimal` con 6 decimales, 10 s, 2 reintentos, 60 s de pausa) y reglas del servicio (calentamiento × 1,5, calendario por unión, 6 horas, 16:15 ET, invalidación por split);
  - sección 3.2: `cierre_sin_ajustar = cierre × F(fecha)`, atomicidad de la caché, lectura con `ticker = ANY(:t) AND fecha BETWEEN :d AND :h` y bloqueo `pg_advisory_xact_lock` por ticker;
  - sección 4: `503` con `Retry-After` solo si la caché no cubre el rango, y `422` con los tickers sin histórico.

## Goals / Non-Goals

**Goals:**
- Que ninguna lectura vea una mezcla de precios de antes y después de un split, y que una cobertura nunca declare fechas que no estén guardadas.
- Que como mucho haya una descarga por ticker cada 6 horas, aunque lleguen peticiones simultáneas.
- Que todo lo que se pueda calcular sin I/O (normalización, rango, calendario, barra del día, plan de descargas) sea una función pura del dominio, probada con los ejemplos numéricos del readme.

**Non-Goals:**
- Persistir los eventos de split más allá de `ultimo_split`.
- Descargar en segundo plano o con un planificador: el servicio solo descarga cuando una petición lo necesita.
- Convertir las series a pandas: lo hace cada consumidor (BE-03, BE-04) en su frontera.

## Decisions

### M1. Piezas y flujo

```mermaid
flowchart LR
    UC[Caso de uso de un endpoint<br/>BE-07, BE-03, BE-04...] --> S["application/mercado.py<br/>ServicioMercado.obtener(tickers, primera_compra, sesiones)"]
    S --> K[[Reloj]] -.-> RNY[RelojNuevaYork · ahora en ET]
    S --> D["domain/mercado.py<br/>rango · plan · normalizar · validar_barras<br/>barra del día · calendario · alinear"]
    S --> P[[ProveedorPrecios]]
    P -.-> YF["adapters/precios/yfinance.py<br/>auto_adjust=False · reintentos · pausa 60 s"]
    P -.-> FI["adapters/precios/ficheros.py<br/>CSV de app/recursos/precios-demo/"]
    S --> C[[CachePrecios]] -.-> SQL["infrastructure/db/cache_precios.py<br/>bloqueo por ticker · upsert · reemplazo · lectura"]
    SQL --> DB[(PRECIO_DIARIO<br/>COBERTURA_PRECIO)]
```

`ServicioMercado.obtener(tickers, primera_compra, sesiones_calentamiento) -> DatosMercado`:
1. calcula el rango con calentamiento y la última fecha cerrada (M4, M5);
2. dentro de una transacción con el bloqueo de los tickers, lee las coberturas, planifica las descargas (M6), llama al proveedor, normaliza (M3), valida con `validar_barras`, descarta la barra del día y escribe (M7);
3. si el proveedor falla, revierte y sigue con la caché si la cubre (M8);
4. lee el rango de la caché en una consulta y devuelve `DatosMercado`.

`DatosMercado` contiene:
- por ticker, la lista de `BarraDiaria` ordenada por fecha (las dos series, ya en `Decimal`);
- `sin_historico`: los tickers sin ninguna barra en el rango;
- `ultima_sesion`: la fecha más reciente con datos;
- `actualizado_en`: el instante de la cobertura más antigua;
- `desactualizada`: `True` si se ha servido la caché porque el proveedor ha fallado.

El servicio no decide qué es un error: `TickersSinHistorico` lo lanza el caso de uso que lo necesita (la TWR, en BE-03). El índice de referencia se pide en una llamada aparte con el mismo método.

**Alternativa descartada:** un servicio en el dominio con los puertos inyectados. El dominio no hace I/O (sección 2.1), así que el servicio va en `application/` y el dominio solo aporta funciones puras.

### M2. Puerto `ProveedorPrecios` y sus adaptadores

```python
class ProveedorPrecios(Protocol):
    fuente: str  # "yfinance" | "ficheros", el valor de PRECIO_DIARIO.fuente
    def obtener(self, tickers: Sequence[str], desde: date, hasta: date) -> dict[str, RespuestaTicker]: ...
```

`RespuestaTicker` contiene:
- `filas`: lista de mapeos `fecha`, `ticker`, `apertura`, `maximo`, `minimo`, `cierre`, con los precios ya pasados por `a_decimal` (`None` si no son un número finito);
- `ajuste`: `"splits"` si el OHLC ya viene ajustado por splits (yfinance) o `"ninguno"` si viene tal cual se negoció (ficheros);
- `splits`: lista de `(fecha, proporcion)` en el rango, con la proporción en `Decimal` (10:1 → `10`; 1:10 → `0.1`).

Clasificación de los errores:
- **Ticker sin filas:** se devuelve con `filas` vacías, no lanza nada. Una llamada pide varios tickers, y que uno no tenga datos no invalida los demás. Equivale a `TickerSinDatos` de la sección 2.2.
- **Fallo de la llamada:** `ProveedorNoDisponible`, con un motivo fijo por clase (`red`, `tiempo agotado`, `límite de peticiones`, `error del servidor`, `respuesta no válida`) y `reintentar_en`. Nunca lleva texto del proveedor.

**yfinance** (`yf.download(simbolos, start, end + 1 día, auto_adjust=False, actions=True, group_by="ticker", threads=False, progress=False, timeout=10)`):
- **Ajuste:** con `auto_adjust=False`, `Open/High/Low/Close` vienen ajustados por splits y no por dividendos; `Adj Close` no se usa.
- **Splits:** `Stock Splits` distinto de 0 da los eventos del rango.
- **Clasificación de errores:**
  - `YFRateLimitError` → límite de peticiones;
  - error HTTP 5xx → error del servidor;
  - timeout y errores de conexión → red y tiempo agotado;
  - un `DataFrame` vacío con errores registrados por yfinance para todos los tickers, o una respuesta HTML → respuesta no válida.
- **Reintentos:** 2, con esperas de 1 s y 2 s, solo ante límite de peticiones o error del servidor.
- **Pausa:** tras el fallo definitivo, el adaptador guarda el instante y durante 60 s lanza `ProveedorNoDisponible` sin llamar. La espera y el reloj monotónico se inyectan para los tests.
- **Registro:** el logger `yfinance` se silencia (`CRITICAL`), y el adaptador registra una línea propia con la clase del fallo, sin el mensaje.

**Ficheros:** `<SIMBOLO>.csv` (`fecha,apertura,maximo,minimo,cierre`, precios tal cual se negociaron) y `splits.csv` (`simbolo,fecha,proporcion`) en un directorio que recibe el constructor, por defecto `app/recursos/precios-demo/`.
- Filtra el rango y devuelve `ajuste = "ninguno"`.
- Ticker sin fichero → `filas` vacías.
- Fichero ilegible → `ProveedorNoDisponible("respuesta no válida")`.
- La ruta se resuelve y se comprueba que queda dentro del directorio, aunque el patrón de ticker ya excluye `/`.

**Traducción de símbolos:** `BRK.B` → `BRK-B` al pedir y `BRK-B` → `BRK.B` al responder, en los dos adaptadores, para que la clave de la caché sea siempre el ticker del XLSX.

**Alternativas descartadas:**
- **`yf.Ticker(t).history` por ticker:** N llamadas en lugar de una, y más probabilidad de límite de peticiones.
- **`auto_adjust=True`:** ajusta también por dividendos, y entonces `cierre × F` no reconstruiría el cierre sin ajustar.
- **Que `TickerSinDatos` sea una excepción:** cortaría la llamada de todos los tickers por uno.

### M3. Normalización pura a dos series

`normalizar(respuesta) -> list[dict]` en `domain/mercado.py` produce los mapeos que espera `validar_barras`, con `F(fecha)` igual al producto de las proporciones de los splits con fecha posterior a `fecha` (el día del split ya cotiza después del split):
- `ajuste = "splits"`: OHLC tal cual y `cierre_sin_ajustar = cierre × F(fecha)`;
- `ajuste = "ninguno"`: `cierre_sin_ajustar = cierre` y `apertura, maximo, minimo, cierre ÷ F(fecha)`.

Todo en `Decimal`, redondeado a 6 decimales con `ROUND_HALF_UP`. Un precio `None` o negativo pasa sin tocar, y lo descarta `validar_barras`, que va justo después; así hay un único sitio que decide qué barra es válida.

Ejemplos de los tests:
- split 10:1 el 2024-06-10, cierre ajustado 120,00 el 2024-06-07 → 1.200,00 sin ajustar; el 2024-06-10, 121,00 en las dos series;
- dos splits, 2:1 el 2023-01-03 y 10:1 el 2024-06-10 → `F(2022-12-30) = 20`;
- contrasplit 1:10 → `F = 0,1`;
- en el proveedor de ficheros, 1.200,00 el 2024-06-07 con 10:1 → 120,00 ajustado;
- 100 con 3:1 → 33,333333.

**Alternativa descartada:** validar antes de normalizar. Obligaría a validar dos veces (crudo y normalizado), porque `validar_barras` exige `cierre_sin_ajustar`.

### M4. Rango con calentamiento
`rango_con_calentamiento(primera_compra, sesiones, hasta) -> (desde, hasta)`, con `desde = primera_compra − ⌈sesiones × 1,5⌉ días naturales`. Con 200 sesiones y la primera compra el 2024-03-15 → `desde` 2023-05-20. Sin calentamiento (0 sesiones), `desde` es la primera compra. Se calcula una sola vez por petición para todos los tickers. El número de sesiones lo aporta el llamador: el máximo entre lo que pide la estrategia y el ATR(14) llega con BE-04.

### M5. Última fecha cerrada y barra del día
`Reloj` añade `ahora() -> datetime`, con zona `America/New_York`. `ultima_fecha_cerrada(ahora)` es hoy si son las 16:15 ET o más tarde, y ayer si no. Las barras con fecha posterior se descartan antes de guardar: a las 16:14 la barra del 2025-03-07 no se guarda y a las 16:15 sí. `validar_barras` sigue recibiendo `hoy` para descartar las fechas futuras.

La cobertura nunca llega más allá de la última fecha cerrada. Así, una descarga a las 15:00 deja `hasta` en ayer, y a las 16:30 la falta del extremo derecho fuerza la descarga del cierre del día, sin esperar a que pasen 6 horas.

**Alternativa descartada:** guardar la barra en curso y sobrescribirla al cierre. Durante la sesión no es un cierre, y la sección 2.2 lo prohíbe.

### M6. Plan de descargas
`planificar(coberturas, desde, hasta, ahora) -> Plan`, función pura con dos tipos de operación por ticker:
- **Recarga completa** `[desde, hasta]`: si el ticker no tiene cobertura, o si `desde < cobertura.desde` (el rango se amplía hacia atrás).
- **Refresco** `[cobertura.hasta, hasta]`: si `cobertura.hasta < hasta`, o si `ahora − actualizado_en > 6 h` (exactamente 6 h no refresca). Se vuelve a pedir `cobertura.hasta` para recoger correcciones.

Las recargas de todos los tickers van en una llamada (comparten `desde`). Los refrescos van en otra, desde el `cobertura.hasta` más antiguo. Si un refresco trae un split con fecha posterior a `ultimo_split` (o cualquier split, si `ultimo_split` es nulo), ese ticker pasa a recarga completa desde `min(desde, cobertura.desde)`, en una tercera llamada. Como mucho, tres llamadas por petición.

**Por qué recarga completa al ampliar hacia atrás**, en lugar de descargar solo el tramo `[desde, cobertura.desde − 1]` como dice hoy la sección 2.2:
- `F(fecha)` necesita **todos** los splits posteriores a la fecha, y los del tramo ya guardado no se conservan (solo `ultimo_split`);
- yfinance solo devuelve los splits del rango pedido.

Pedir el tramo más los splits de todo el histórico costaría una llamada por ticker (`Ticker.splits`). Recargar el ticker entero son unos pocos miles de barras, en la misma llamada que el resto, y ocurre solo cuando una importación adelanta la primera compra o una estrategia pide más calentamiento. La sección 2.2 del readme se ajusta a esta regla (tarea 6.1).

**Alternativa descartada:** guardar todos los splits en una tabla nueva. Cambiaría el esquema de DB-01 para un caso poco frecuente.

### M7. Escritura y lectura de la caché

```mermaid
erDiagram
    COBERTURA_PRECIO ||--o{ PRECIO_DIARIO : "cubre (por ticker, sin FK)"
    PRECIO_DIARIO {
        varchar10 ticker PK "CHECK patrón"
        date fecha PK
        numeric18_6 apertura "CHECK > 0; ajustado"
        numeric18_6 maximo "CHECK > 0; >= minimo"
        numeric18_6 minimo "CHECK > 0"
        numeric18_6 cierre "CHECK > 0; ajustado"
        numeric18_6 cierre_sin_ajustar "CHECK > 0"
        varchar fuente "CHECK IN (yfinance, ficheros)"
        timestamptz obtenido_en "NOT NULL"
    }
    COBERTURA_PRECIO {
        varchar10 ticker PK "CHECK patrón"
        date desde "NOT NULL"
        date hasta "NOT NULL; CHECK hasta >= desde"
        timestamptz actualizado_en "NOT NULL"
        date ultimo_split "NULL si no hay splits"
    }
```

Sin cambios de esquema. `CachePreciosSql` implementa:
- **`en_exclusiva(tickers)`:** un context manager con una transacción que toma `pg_advisory_xact_lock(hashtext('precio:' || ticker))` por cada ticker, en orden alfabético para no crear interbloqueos. Dentro se releen las coberturas, así que una segunda petición simultánea espera y encuentra la caché ya fresca, sin volver a llamar al proveedor.
- **`refrescar(ticker, barras, hasta, fuente)`:** `INSERT … ON CONFLICT (ticker, fecha) DO UPDATE` de las barras y actualización de `hasta` y `actualizado_en`, en la misma transacción.
- **`recargar(ticker, barras, desde, hasta, ultimo_split, fuente)`:** `DELETE` de todas las filas del ticker, `INSERT` del histórico normalizado y upsert de la cobertura, en la misma transacción. Cada lectura es una sola sentencia en `READ COMMITTED`, así que ve el histórico anterior entero o el nuevo entero, nunca una mezcla.
- **`leer(tickers, desde, hasta)`:** `SELECT … WHERE ticker = ANY(:t) AND fecha BETWEEN :d AND :h ORDER BY ticker, fecha`, que aprovecha la PK.
- **`coberturas(tickers)`.**

Una recarga sin filas (salida a bolsa posterior al rango, o ticker inexistente) también guarda la cobertura. El ticker queda en `sin_historico` y no se vuelve a pedir hasta pasadas 6 horas.

**Alternativa descartada:** soltar la transacción durante la llamada al proveedor. Dos peticiones descargarían lo mismo; con un solo usuario, mantener la transacción durante unos segundos es más barato que el doble de llamadas y el riesgo de límite de peticiones.

### M8. Proveedor caído y caché desactualizada
Si alguna llamada lanza `ProveedorNoDisponible`, se revierte la transacción de escritura (no se guarda nada a medias) y:
- si todos los tickers pedidos tienen cobertura con `desde ≤ desde pedido`, se lee la caché aunque `hasta` sea antiguo, y se devuelve `desactualizada = True` con su `actualizado_en`;
- si alguno no la tiene, se vuelve a lanzar `ProveedorNoDisponible` con `reintentar_en` (los segundos que faltan de la pausa de 60 s).

Si la caché está fresca, no se llama al proveedor y su estado da igual.

### M9. Calendario de sesiones y alineación
- `calendario(series)`: la unión ordenada de las fechas con datos de los tickers de la cartera, sin el índice.
- `alinear(serie, calendario)`: para cada fecha del calendario desde la primera barra del ticker, la barra de esa fecha o la anterior marcada como `rellenada`; antes de la primera barra no hay valor.

Ejemplo: `AAPL` con 03-03, 03-04 y 03-05, y `MSFT` con 03-03 y 03-05 → calendario 03-03, 03-04 y 03-05, y `MSFT` el 03-04 con el cierre del 03-03.

**Alternativa descartada:** `pandas_market_calendars`. Es una dependencia más, y la sección 2.2 ya decide la unión.

### M10. Errores de dominio y traducción HTTP
- `ProveedorNoDisponible(reintentar_en: int)` → `503`, `urn:traide:error:datos-mercado-no-disponibles`, "Los datos de mercado no están disponibles. Vuelve a intentarlo en N s.", `reintentar_en` y cabecera `Retry-After`.
- `TickersSinHistorico(tickers)` → `422`, `urn:traide:error:tickers-sin-historico`, con `tickers` ordenados. Los tickers salen de la cartera, que ya cumple el patrón, no de la petición.

Se registran en el manejador único de `api/errores.py` y se prueban con rutas registradas solo en el test, como en SEC-01.

### M11. Composición
- **`crear_app`:** crea el proveedor una sola vez, según `ajustes.proveedor_precios`, y lo guarda en `app.state.proveedor`. La pausa de 60 s es estado del proceso.
- **`api/dependencias.py`:** `obtener_servicio_mercado(request)` monta `ServicioMercado(app.state.proveedor, CachePreciosSql(app.state.fabrica), obtener_reloj())`. Ningún endpoint lo usa todavía; BE-07 es el primero.
- **Datos de demo, anclados al XLSX:** `app/scripts/generar_precios_demo.py` genera las series de días laborables desde el 2023-01-02 hasta el 2026-11-27 a partir de las posiciones de la cartera:
  - **Fuente:** por defecto, las posiciones del seed (`POSICIONES_SEED`). Con `--xlsx <fichero>`, las de un XLSX leído con `LectorXlsx` y `validar_filas`, que es como BE-08 regenerará los CSV desde `cartera-ejemplo.xlsx`.
  - **Anclas:** cada precio de compra y de venta del XLSX es el cierre del CSV en esa fecha. Si la fecha no es laborable, el ancla va al día laborable siguiente.
  - **Entre anclas:** un puente browniano en logaritmo del precio, con semilla fija por ticker. Así los cierres pasan exactamente por los precios del XLSX, y el resto de la serie es determinista.
  - **OHLC:** la apertura sale del cierre anterior con un pequeño ruido; el máximo y el mínimo, de la apertura y el cierre con un margen.
  - **`SPY`:** sin anclas.
  - **Sin splits:** los precios del XLSX no se ajustan por splits (limitación de la sección 1.2), así que un split en la demo falsearía la valoración. `splits.csv` queda con solo la cabecera.

  El split 10:1 de `NVDA` el 2024-06-10 vive en un directorio de fixtures de los tests (`tests/fixtures/precios/`), no en la demo. Los datos son sintéticos y el `README` de la carpeta lo dice. Fuera de la demo (`PROVEEDOR_PRECIOS=yfinance`), todos los precios salen del proveedor.

  **Alternativas descartadas:**
  - **Paseos aleatorios libres:** la demo daría rendimientos sin relación con los precios del XLSX.
  - **Valorar solo con los precios del XLSX, sin proveedor de ficheros:** no habría histórico para los indicadores ni el backtest sin conexión.

### M12. Tests
- **Unitarios (dominio):** normalización (M3), rango (M4), última fecha cerrada (M5), plan (M6) y calendario (M9), con los ejemplos de arriba y una cobertura del 100 % de `domain/mercado.py`.
- **Unitarios (servicio):** con un proveedor falso que cuenta llamadas, una caché en memoria y un reloj fijo.
- **Contrato (`tests/contract/test_proveedor_precios.py`):** una sola batería parametrizada por adaptador:
  - rango filtrado;
  - `BRK.B` ↔ `BRK-B`;
  - `Decimal` con 6 decimales;
  - ticker sin datos con `filas` vacías;
  - split 10:1 de `NVDA` el 2024-06-10 con la reconstrucción de M3.

  Contra el proveedor de ficheros se ejecuta siempre; contra yfinance, solo con `pytest -m red`. La clasificación de errores, los reintentos y la pausa de yfinance se prueban con `yf.download` sustituido por un doble.
- **Integración (Testcontainers):** los casos de arquitectura de la sección 2.6:
  - la caché evita una segunda llamada;
  - la invalidación por split no deja lecturas mezcladas, con un hilo que lee en bucle durante la recarga y comprueba que cada lectura es toda de la base anterior o toda de la nueva;
  - la barra del día en curso no se guarda;
  - con el proveedor caído, se sirve la caché que cubre el rango y se lanza `ProveedorNoDisponible` si no lo cubre;
  - el `503` lleva `Retry-After`, comprobado con una ruta de prueba.

  También dos peticiones simultáneas hacen una sola llamada.
- **`pyproject.toml`:** la marca `red` y `-m "not red"` en `addopts` (un `-m red` explícito lo sustituye).

## Ajustes durante la implementación

- **Decisiones confirmadas con el usuario antes de implementar:**
  - un ticker sin barras del proveedor es un resultado vacío, no un error (M2); los tickers vigilados sin posiciones quedan fuera del MVP;
  - solo se usa el cierre de la sesión regular, sin *after-hours*, y la barra del día se guarda desde las 16:15 ET (M5);
  - la transacción abierta durante la llamada al proveedor es aceptable con un solo usuario (M7);
  - los CSV de demostración se anclan a los precios del XLSX (M11).
- **yfinance 1.8 (M2):** `yf.download` captura las excepciones de cada ticker y no las devuelve, así que no se pueden clasificar los errores. El adaptador llama a `Ticker.history(auto_adjust=False, actions=True, timeout=10)` por ticker, con `yf.config.debug.hide_exceptions = False`. Son las mismas peticiones HTTP que hace `download` por dentro, que también pide los tickers de uno en uno. La clasificación se hace por el nombre de las clases de yfinance y curl_cffi:
  - un símbolo desconocido llega como `HTTPError 404` y significa "ticker sin datos", comprobado con la batería `-m red`;
  - `YFPricesMissingError` con `status_code = 5xx` en su texto es un error del servidor.
- **`a_decimal` con `numpy.float64`:** con numpy 2, `repr(np.float64(x))` es `np.float64(x)` y rompía la conversión de SEC-01 con los valores de pandas. Ahora convierte antes a `float` nativo, con un test de regresión.
- **`registrar_descartes` se inyecta** en `ServicioMercado` desde la composición, para que `application/` no importe `infrastructure/`.
- **`obtener_servicio_mercado`** recibe el reloj con `Depends(obtener_reloj)`, para que los tests puedan sustituirlo.
- **Fixtures de precios:** `tests/fixtures/precios/` incluye `NVDA` con el split 10:1 (cierre de 1.200,00 el 2024-06-07), `BRK-B` y un CSV malformado.

## Implicaciones de seguridad (datos de un tercero)

| Riesgo (sección 2.5) | Mitigación en este change |
|---|---|
| Datos del proveedor manipulados o corruptos | Toda barra pasa por `validar_barras` (SEC-01) después de normalizarse y antes de guardarse; los CHECK de DB-01 son la segunda barrera |
| Texto del proveedor en respuestas o logs (XSS, inyección en logs) | Motivos fijos por clase de error; el logger de yfinance se silencia; nunca se guarda ni se devuelve un mensaje del proveedor |
| Disponibilidad (proveedor lento o con límite de peticiones) | Timeout de 10 s, como mucho 2 reintentos, pausa de 60 s y caché desactualizada antes que `503` |
| Recorrido de rutas en el proveedor de ficheros | El ticker cumple `^[A-Z.\-]{1,10}$`, y la ruta resuelta debe quedar dentro del directorio |
| Dependencia nueva (cadena de suministro) | `yfinance` fijado en `uv.lock` y revisado por `pip-audit` en el CI |

## Risks / Trade-offs

- **[Riesgo] yfinance cambia su API o su formato de errores** (no es una API oficial) → todo queda dentro del adaptador, la batería `-m red` lo detecta y el proveedor de ficheros mantiene la demo y el CI sin red.
- **[Riesgo] La clasificación de errores de yfinance depende de su versión** → los tests del adaptador usan un doble de `yf.download` con cada forma de fallo conocida, y la versión queda fijada en `uv.lock`.
- **[Sacrificio] Transacción abierta durante la llamada al proveedor** (hasta unos 30 s con reintentos) → aceptable con un solo usuario; evita descargas dobles.
- **[Sacrificio] Recarga completa al ampliar el rango hacia atrás** (M6) → descarga más barras de las estrictamente necesarias, pero sin tabla de splits y en la misma llamada.
- **[Riesgo] Un split que el proveedor publica con retraso** deja durante un tiempo la caché en la base antigua → el siguiente refresco que lo traiga dispara la recarga completa del ticker.
- **[Sacrificio] El calendario por unión** no ve un festivo en el que ningún ticker cotiza, ni distingue un ticker suspendido de uno sin negociación → coherente con la sección 2.2; el relleno con el cierre anterior lo cubre.

## Migration Plan

1. Sin cambios de esquema. `uv sync --frozen` con `yfinance` y la imagen se reconstruye con `docker compose up --build`.
2. Con `PROVEEDOR_PRECIOS=ficheros`, la demo funciona sin conexión con los CSV de `app/recursos/precios-demo/`.
3. **Rollback:** revertir el commit. La caché solo contiene datos válidos para el esquema actual, y se puede vaciar sin pérdida (`TRUNCATE precio_diario, cobertura_precio`).
