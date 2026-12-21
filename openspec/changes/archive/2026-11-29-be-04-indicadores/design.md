# Design

## Context

Ver proposal.md (Why). Estado de partida:

- **Dominio:** `app/domain/indicadores/` y `app/domain/estrategias/` existen pero vacíos (`__init__.py`). El contrato de import-linter prohíbe en el dominio `fastapi`, `sqlalchemy`, `yfinance` y `pandas`, pero no `talib`, que el readme sí prohíbe.
- **TA-Lib:** no está en `pyproject.toml` ni en `uv.lock`. Hay wheel binario (`ta-lib 0.8.3.post1` resuelve con `--only-binary`), así que el Dockerfile (`uv sync --frozen --no-dev`) no necesita compilador.
- **Precios (BE-02):** `ServicioMercado.obtener(tickers, fecha_base, sesiones_calentamiento)` devuelve barras con `cierre` ajustado por splits y `cierre_sin_ajustar`, y pide desde `fecha_base − ⌈sesiones × 1,5⌉` días naturales. Ampliar el rango hacia atrás recarga el ticker.
- **Errores y validación:** el manejador de `RequestValidationError` ya responde `400` con el nombre del parámetro y un motivo fijo, sin repetir el valor (`int_parsing` → "debe ser un número entero", `extra_forbidden` → "campo no admitido"). `CarteraNoImportada` (`409`), `ProveedorNoDisponible` (`503`) y `TickersSinHistorico` (`422`) ya están mapeados. Faltan `404` y el `400` de dominio.
- **Fijado por la spec y la sección 3.2 del readme:** RSI de Wilder (seed con la SMA de los n primeros), SMA, ATR de Wilder, intensidades, histórico mínimo (`periodo` en SMA, `periodo + 100` en RSI y ATR) y la serie que usa cada feature (OHLC ajustado por splits en los indicadores).

## Goals / Non-Goals

**Goals:**
- Que el cálculo numérico viva detrás de un puerto y el dominio no importe TA-Lib.
- Que las reglas de señal, intensidad, mínimo y racha sean funciones puras que BE-05 y BE-06 reutilicen sin pasar por HTTP.
- Que los valores de TA-Lib coincidan con los de referencia publicados (StockCharts) y con una implementación independiente de Wilder.

**Non-Goals:**
- Estrategias con más de un indicador o con ATR (BE-06 lo usa para el stop-loss).
- Indicadores en `Decimal`: son razones sin unidad monetaria, y la sección 2.2 del readme los deja en `float64`.

## Decisions

### E1. Puerto `IndicadoresTecnicos` en el dominio

```mermaid
flowchart LR
    R["routers/estrategias.py"] --> S["consultar_senales / consultar_historico"]
    S --> M["ServicioMercado.obtener<br/>(tickers abiertos, hoy − 1 año, calentamiento = mínimo de la estrategia)"]
    S --> E["domain/estrategias<br/>evaluar(estrategia, parámetros, barras, indicadores)"]
    E --> P[["domain/indicadores/puerto.py<br/>IndicadoresTecnicos"]]
    P -.-> T["adapters/indicadores/talib.py"]
    E --> J["PuntoSenal por sesión<br/>→ señal actual, desde, cambios"]
```

```python
class IndicadoresTecnicos(Protocol):
    def rsi(self, cierres: Sequence[float], periodo: int) -> list[float | None]: ...
    def sma(self, cierres: Sequence[float], periodo: int) -> list[float | None]: ...
    def atr(self, maximos, minimos, cierres, periodo: int) -> list[float | None]: ...
```

Cada método devuelve una lista **alineada con la entrada**: `None` donde el indicador aún no tiene valor. El puerto vive en `domain/` (no en `application/`) porque lo usa el propio dominio; el adaptador lo implementa con `talib.RSI`, `talib.SMA` y `talib.ATR` sobre `numpy` y convierte `NaN` en `None`. `app.domain` no importa `talib` ni `numpy`: el adaptador convierte las listas.

- **Alternativa descartada:** implementar Wilder a mano en producción. Sale en 20 líneas, pero el catálogo crecerá (MACD, Bollinger) y TA-Lib ya está decidido en el readme; la implementación propia vive **solo en los tests** como oráculo independiente.
- **Alternativa descartada:** pasar `pandas.Series`. Mete pandas en el dominio, que el contrato prohíbe.

### E2. Histórico mínimo y "Sin datos suficientes"

`minimo_sesiones` (en `puerto.py`): SMA → `periodo`; RSI y ATR → `periodo + 100`. Una sesión `i` (contando desde 0) se puede evaluar si `i + 1 ≥ minimo`; antes de eso su señal es "Sin datos suficientes" con intensidad 0 y valores `None`. El RSI de TA-Lib ya tiene valor desde `periodo`, pero se ignora hasta el mínimo, para que el arranque del suavizado no altere los valores mostrados (spec "Histórico mínimo de los indicadores"). Un ticker sin ninguna barra tiene 0 sesiones: "Sin datos suficientes", no `422`.

### E3. Catálogo, parámetros y validación

`domain/estrategias/catalogo.py` define `Parametro(nombre, etiqueta, defecto, minimo, maximo)` y `Estrategia(id, nombre, indicador, descripcion, parametros, coherencia)`; `obtener(id)` lanza `EstrategiaInexistente`. Parámetros (todos enteros, delta de la spec):

| Estrategia | Parámetro | Defecto | Mín. | Máx. | Coherencia |
|---|---|---|---|---|---|
| `rsi` | `periodo` | 14 | 2 | 100 | |
| | `sobreventa` | 30 | 1 | 50 | `sobreventa < sobrecompra` |
| | `sobrecompra` | 70 | 50 | 99 | |
| `cruce-medias` | `media_corta` | 50 | 2 | 200 | `media_corta < media_larga` |
| | `media_larga` | 200 | 3 | 400 | |

`validar_parametros(estrategia, dados)` combina los valores dados con los por defecto y lanza `ParametrosNoValidos(parametro, motivo)`, con un motivo **fijo** y el nombre del parámetro, nunca el valor: "no pertenece a la estrategia", "fuera de rango", "debe ser menor que sobrecompra". Los rangos máximos acotan el calentamiento: RSI(100) necesita 200 sesiones y la media de 400 sesiones, unos 600 días.

- **Alternativa descartada:** parámetros decimales para los umbrales. Complica la validación y el contrato; el readme usa umbrales enteros (30, 70).
- **Alternativa descartada:** una ruta distinta por estrategia. El catálogo crecerá; una ruta genérica con parámetros de consulta no cambia el contrato al añadir una.

### E4. Reglas, intensidad y comparación

- **RSI:** `rsi < sobreventa` → Compra, `rsi > sobrecompra` → Venta, si no Mantener (RSI = 30 con sobreventa 30 es Mantener). Intensidad: `(sobreventa − RSI) ÷ sobreventa × 100` y `(RSI − sobrecompra) ÷ (100 − sobrecompra) × 100`.
- **Cruce de medias:** `corta > larga` → Compra, `corta < larga` → Venta, igual → Mantener. Intensidad `min(100, |corta − larga| ÷ larga × 1000)`. La igualdad se decide **tras redondear a 6 decimales** para que `float` no convierta dos medias iguales en un Compra de intensidad 1e-12.
- Mantener y "Sin datos suficientes" tienen intensidad 0. La intensidad va redondeada a 2 decimales y el valor del indicador a 4 al serializar, sin tocar el cálculo.
- Las reglas son funciones de un `float` (o dos) y los umbrales, sin tocar el puerto, para probarlas con los valores de la spec (RSI 25, 78, 50, 15; medias 105/100, 95/100, 130/100).

### E5. Ventana de datos y fecha desde la que se mantiene

- **Señales:** se piden las barras de los tickers con posición **abierta** (los cerrados no tienen señal) con `fecha_base = hoy − 365 días` y `sesiones_calentamiento = minimo_sesiones(estrategia)`. Se evalúan todas las sesiones recibidas y se devuelve la última.
- **Histórico:** `desde` por defecto `hoy − 365 días` y `hasta` la última sesión; calentamiento igual que arriba, y la respuesta se recorta a `[desde, hasta]`. `desde > hasta` o un rango de más de 5 años → `400`.
- **Desde:** sobre la serie de señales evaluada, se recorre hacia atrás desde la última sesión mientras la señal sea la misma y la sesión se pueda evaluar; la fecha es la de la primera sesión de esa racha. Si la racha llega al inicio de lo evaluable, "desde" es esa primera sesión evaluable. Una señal que dure más de un año aparece desde el principio de la ventana: es el límite documentado en la spec.
- **Cambios de señal** (histórico): las sesiones donde la señal evaluable difiere de la anterior evaluable; la primera sesión evaluable no es un cambio.
- **Alternativa descartada:** pedir todo el histórico disponible para que "desde" sea exacto. Obligaría a una descarga completa por ticker en la primera consulta y a una recarga cada vez que se cambia un parámetro.
- **Sacrificio:** cambiar a una estrategia que necesita más calentamiento amplía la caché hacia atrás y recarga el ticker (BE-02). Es una vez por ticker y estrategia.

### E6. Casos de uso y errores

`consultar_senales(repositorio, mercado, reloj, indicadores, estrategia_id, parametros)`:
1. `obtener(estrategia_id)` → `EstrategiaInexistente` (`404`) y `validar_parametros` → `ParametrosNoValidos` (`400`), **antes** de leer la cartera;
2. lee la cartera; si está vacía, `CarteraNoImportada` (`409`);
3. pide los precios de los tickers abiertos; `ProveedorNoDisponible` se propaga (`503`);
4. por ticker, `evaluar` y construye la entrada; un ticker sin barras es "Sin datos suficientes".

`consultar_historico` añade `TickerFueraDeCartera` (`404`) si el ticker no tiene posición abierta. El orden de los errores es estrategia → parámetros → cartera → ticker → proveedor. Los tres errores nuevos son `ErrorDeDominio` con motivo fijo; el `404` no repite el identificador de la petición.

- **Alternativa descartada:** `422` por ticker sin histórico como en la TWR. Una señal es por ticker y un ticker opaco no debe hacer caer los demás; la spec ya prevé "Sin datos suficientes".

### E7. Contrato HTTP

- `GET /api/estrategias` → lista de `{id, nombre, indicador, descripcion, parametros: [{nombre, etiqueta, defecto, minimo, maximo}]}`. No usa cartera ni proveedor.
- `GET /api/estrategias/{id}/senales?periodo=…` → `{estrategia, parametros: {…}, senales: [{ticker, senal, intensidad, valores: {rsi}|{media_corta, media_larga}, fecha_sesion, desde}]}`; `senal` es `Compra`, `Venta`, `Mantener` o `Sin datos suficientes`; orden alfabético por ticker.
- `GET /api/estrategias/{id}/senales/{ticker}/historico?desde=…&hasta=…` → `{estrategia, ticker, parametros, serie: [{fecha, cierre, valores, senal, intensidad}], cambios: [{fecha, senal}]}`.
- Los parámetros de consulta se declaran con un modelo Pydantic con `extra="forbid"` y enteros opcionales (`periodo`, `sobreventa`, `sobrecompra`, `media_corta`, `media_larga`): un tipo inválido o un campo desconocido es `400` por el manejador común y el valor no se repite (escenarios `Tipo de parámetro no válido` y `Valor de la petición no repetido`). El ticker de la ruta se valida con `^[A-Z.\-]{1,10}$` tras pasarlo a mayúsculas.
- **Alternativa descartada:** un `GET` con cuerpo JSON de parámetros. Los `GET` con cuerpo no son portables y el contrato ya usa parámetros de consulta en `/recomendaciones`.

### E8. Dependencia, fronteras y tests

- `TA-Lib>=0.6.5` en `[project.dependencies]` y `uv lock`; `talib` y `numpy` añadidos a los módulos prohibidos del dominio en `pyproject.toml`.
- **Contrato (adaptador):** RSI(14) contra los valores de las hojas de StockCharts ChartSchool (tolerancia 1e-6, coincide a 1e-14); una implementación mínima de Wilder **solo en los tests** como oráculo independiente, con series de 114 y 250 sesiones; y el SMA con la media aritmética. **El ATR no puede igualar a StockCharts a 1e-6 desde el arranque:** TA-Lib semilla con los TR de las sesiones 1-14 y la hoja con los de 0-13 (`TR_0 = H − L`), así que difieren unas milésimas en la hoja de 30 sesiones. Se prueba el ATR de TA-Lib contra el oráculo con su semilla (1e-9), el oráculo con la semilla de StockCharts contra la hoja (1e-9) y que ambas convenciones convergen: menos de una milésima con 114 sesiones y menos de 1e-6 con 250. Es justo lo que cubre el histórico mínimo de `periodo + 100`.
- **Unitarios (dominio):** los ejemplos de la spec, uno por escenario, con un indicador **falso** (que devuelve valores fijos) para no depender de TA-Lib; cobertura del 100 % de `domain/indicadores` y `domain/estrategias`.
- **Unitarios (casos de uso):** dobles de repositorio, mercado y reloj.
- **Integración:** la app real con el reloj fijo y un proveedor de dobles; un test por escenario de `[BE-04]`, incluidos los cuatro de `seguridad-api`.

## Implicaciones de seguridad

| Riesgo | Mitigación |
|---|---|
| Parámetros de consulta como entrada no confiable | Enteros acotados con `extra="forbid"` y rango; los errores nombran el parámetro y nunca repiten el valor |
| Cálculo caro por parámetros extremos | Máximos acotados (RSI 100, media 400); el endpoint es de solo lectura sobre la caché y no tiene límite de peticiones (`seguridad-api`) |
| Texto del proveedor en la respuesta | `ProveedorNoDisponible` con motivo fijo; el escenario del mensaje con marcado se prueba por HTTP |
| Ticker de la ruta | Patrón `^[A-Z.\-]{1,10}$` y el `404` no repite el valor |
| Nueva dependencia binaria | `TA-Lib` entra en `pip-audit` con el resto de `uv.lock`; versión fijada por el lock |

## Risks / Trade-offs

- **[Riesgo] Wheel de TA-Lib solo para algunas plataformas** → hay wheel binario para Linux x86-64 y ARM; si faltara, la instalación fallaría pronto en `uv sync`. El job `backend-tests` lo detecta en el primer push.
- **[Riesgo] La primera consulta de una estrategia amplía la caché hacia atrás** y puede tardar unos segundos con yfinance → una vez por ticker; después sirve la caché 6 horas.
- **[Sacrificio] "Desde" limitado a la ventana de un año más el calentamiento** → documentado en la spec con su escenario.
- **[Riesgo] Diferencias numéricas entre TA-Lib y la fórmula del readme** (por ejemplo en el periodo de estabilización) → el oráculo de Wilder en los tests lo detecta; el mínimo de `periodo + 100` ya absorbe la diferencia de arranque.

## Migration Plan

1. Sin cambios de esquema. `uv lock` y `uv sync` instalan TA-Lib; `docker compose up --build` reconstruye la imagen de la API.
2. Regenerar `esquema.ts` y `openapi.json` (`npm run tipos`) en el mismo commit; el job `frontend` lo comprueba.
3. **Rollback:** revertir el commit. Los endpoints no escriben nada salvo la caché de precios, que se puede vaciar sin pérdida.
