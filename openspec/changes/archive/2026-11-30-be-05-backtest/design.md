# Design

## Context

Ver proposal.md (Why). Estado de partida:

- **TWR (BE-03):** `rentabilidades_diarias`, `encadenar`, `anualizar` y `curva_base_100` (`domain/rentabilidad.py`) calculan la rentabilidad diaria de la cartera real con flujos y valoran con el cierre sin ajustar. Lanzan `SinSesionesValoradas` si no hay ninguna sesión incluida.
- **Estrategias (BE-04):** `evaluar_serie(estrategia, parámetros, barras, indicadores)` devuelve un `PuntoSenal` por sesión (señal, intensidad, "Sin datos suficientes" antes del mínimo) sobre el **cierre ajustado por splits**, y `minimo_sesiones` da el calentamiento. `validar_parametros` valida los de una estrategia.
- **Precios (BE-02):** `ServicioMercado.obtener(tickers, fecha_base, sesiones_calentamiento)` devuelve barras con `apertura`, `cierre` (ajustados) y `cierre_sin_ajustar`; ampliar el rango hacia atrás recarga el ticker. `calendario` y `alinear` dan la unión de fechas y el relleno.
- **Seguridad (SEC-01):** `POST /api/backtests` ya tiene límite de 10 por minuto y la comprobación de `Origin`/`Sec-Fetch-Site` en los `POST`; los manejadores de errores ya dan `400` en el cuerpo con `ubicacion: cuerpo`, `409`, `422` y `503`.
- **Fijado por la spec y la sección 3.2 del readme:** capital inicial a coste, reparto, ejecución a la apertura siguiente, líneas base, métricas, ordenación, mejoras y sesgo, con ejemplos numéricos.

## Goals / Non-Goals

**Goals:**
- Que el motor y las métricas sean funciones puras en `Decimal`, sin I/O, y que los ejemplos de la spec (3,0 de factor de beneficio, −25 % de drawdown, 16,29 %, 0,79, 0,48…) salgan exactos.
- Que la simulación no use información futura: una decisión en la sesión *t* solo depende de datos hasta *t*.
- Reutilizar `evaluar_serie` y las funciones de la TWR sin duplicarlas, de modo que el backtest de la cartera real dé la misma TWR que `GET /api/cartera/rentabilidad/twr`.

**Non-Goals:**
- Un calendario bursátil o un motor de órdenes: una sesión es una fecha con datos y toda orden se ejecuta a la apertura siguiente.
- Pandas: el motor itera por sesiones sobre `Decimal`, como la TWR.

## Decisions

### B1. Piezas y flujo

```mermaid
flowchart LR
    R["POST /api/backtests"] --> U["ejecutar_backtest(repositorio, mercado, reloj, indicadores, ...)"]
    U --> P[[RepositorioCartera]]
    U --> M1["ServicioMercado.obtener<br/>(todos los tickers, primera compra, calentamiento)"]
    U --> M2["ServicioMercado.obtener<br/>([índice], primera compra, 5 sesiones)"]
    U --> T["domain/rentabilidad.py<br/>TWR de la cartera real"]
    U --> S["domain/backtest.py<br/>simular(estrategia | constante)"]
    S --> E["domain/estrategias/senales.py<br/>evaluar_serie"]
    T & S --> X["domain/metricas.py<br/>Metricas"]
    X --> C["domain/comparativa.py<br/>orden · mejoras · sesgo"]
    C --> J["200 · ResultadoBacktest"]
```

`ejecutar_backtest`:
1. valida la estrategia y los parámetros **antes** de leer la cartera (`404`, `400`) y el criterio `orden` (`400`);
2. lee la cartera (`409` si está vacía), pide los precios de **todos** los tickers desde la primera compra con el calentamiento máximo de las estrategias simuladas (`422` si alguno viene en `sin_historico`; `503` se propaga);
3. pide el índice aparte con 5 sesiones de calentamiento; si falla o no tiene datos, la línea base del índice queda no disponible con el motivo;
4. calcula la cartera real (T de BE-03), simula cada estrategia y las líneas base, calcula las métricas y compone comparativa, mejoras y sesgo.

Se pide **una sola vez** el rango con calentamiento para todos los tickers, como fija la sección 2.2 del readme. El calentamiento es el **máximo** de `minimo_sesiones` entre la estrategia seleccionada (con sus parámetros) y las restantes (por defecto).

### B2. Línea temporal de la simulación

Sea `s0` la primera sesión con fecha igual o posterior a la primera compra real, y `fin` la última sesión con datos.

- Las **decisiones** se toman con el cierre de cada sesión `t ≥ s0` y se **ejecutan a la apertura de la siguiente sesión de ese ticker**. Una decisión en la última sesión no se ejecuta.
- El indicador usa las barras anteriores a `s0` (calentamiento): la señal de `s0` ya es válida si el histórico alcanza el mínimo.
- El valor de la cartera simulada en `s0` es el capital inicial (todo en efectivo, porque ninguna orden se ha ejecutado) y es la **base 100**. La primera sesión incluida es `s0 + 1`; sus rentabilidades son `V_t ÷ V_{t−1} − 1` sin flujos externos, y de ellas salen la TWR, el drawdown, la volatilidad, el Sharpe y la curva.
- El periodo `D` de la TWR anualizada es `fin − primera compra real`, el mismo que el de la cartera real, para que las cinco filas de la comparativa usen la misma regla (anualizada o acumulada).

- **Alternativa descartada:** ejecutar al cierre de `t`. Es el sesgo de anticipación que la spec prohíbe: la señal depende del cierre de `t`.
- **Sacrificio:** la curva de las simulaciones empieza una sesión después que la de la cartera real, que valora desde la sesión de su primera compra.

### B3. Capital inicial y reparto

`capital_inicial` = el máximo, por fecha, de la suma de `cantidad × precio_de_compra` de las posiciones abiertas, medido a coste. Una posición está abierta en una fecha `d` si `compra ≤ d < venta` (o sin venta): en una fecha con una venta y una compra la venta ya se descuenta, como en la TWR. Se calcula con un barrido de eventos, no recorriendo todas las posiciones por fecha. Se reparte a partes iguales entre los **tickers distintos de la cartera** (abiertos y cerrados). La parte de un ticker sin barras en `s0` queda como efectivo hasta que tenga señal.

### B4. Motor de simulación

`simular(decisiones, series, capital, tickers) → Simulacion(curva, operaciones, valores, exposicion)`, con `decisiones: Mapping[ticker, Mapping[fecha, senal]]`. Por ticker mantiene `efectivo` (su parte) y `cantidad` (fracciones, en `Decimal`). Con la señal Compra y sin posición compra `efectivo ÷ apertura`; con Venta y con posición vende todo a la apertura; Mantener y "Sin datos suficientes" no hacen nada; Compra con posición o Venta sin ella, tampoco. El valor diario es `Σ efectivo + cantidad × cierre`, con el cierre de cada ticker rellenado con el anterior (`alinear`).

- `operaciones`: por compra, `ticker`, `fecha_entrada`, `precio_entrada`, `fecha_salida`, `precio_salida` y `resultado = cantidad × (salida − entrada)`; una posición abierta al final tiene `fecha_salida` y `precio_salida` vacíos y se valora al último cierre.
- **Sin sesgo de anticipación (propiedad):** simular con la serie completa y con la recortada en el día `d` da las mismas operaciones hasta `d`. Se prueba como propiedad (T9).
- **Rendimiento:** el bucle recorre sesiones × tickers con un diccionario de posiciones, sin pandas. Con 20 tickers, 1.000 sesiones y 4 simulaciones se prueba un máximo de 5 segundos.

- **Líneas base:** `buy-hold` es una simulación con la señal constante Compra en `s0` para cada ticker; la del **índice** invierte todo el capital en el índice con la misma regla, sobre su serie (`apertura` ajustada). Ambas comparten el motor y las métricas, y por tanto `operaciones` vacía de ventas.
- **Alternativa descartada:** calcular las líneas base con fórmulas cerradas. Dos caminos distintos para el mismo resultado y más sitios donde equivocarse con el calendario.

### B5. Métricas (`domain/metricas.py`)

`Metricas` agrupa TWR acumulada y anualizada, `max_drawdown`, las métricas de posiciones cerradas, `volatilidad_anualizada`, `sharpe`, `calmar`, `exposicion`, `compras`, `ventas`, `operaciones` y `motivos` (motivo de cada valor no disponible).

- **Máximo drawdown:** mínimo de `v ÷ máximo_previo − 1` sobre la curva base 100 **incluyendo el 100 inicial** (100, 120, 90, 130 → −25 %).
- **Posiciones cerradas:** resultado = `cantidad × (venta − compra)`. `pct_ganadoras` = ganadoras (resultado > 0) ÷ cerradas; `ganancia_media` y `perdida_media` son la media de las ganadoras y de las perdedoras; `factor_beneficio` = Σ ganancias ÷ |Σ pérdidas| (150 ÷ 50 = 3,0); `duracion_media_dias`, la media de `venta − compra`. Sin cerradas, todo es no disponible. Sin pérdidas, el factor de beneficio es no disponible con el motivo "sin pérdidas"; una posición con resultado 0 no es ganadora ni perdedora.
- **Volatilidad:** desviación típica muestral (n − 1) de las rentabilidades de las sesiones incluidas × √252, en `Decimal` con `sqrt`; no disponible con menos de 20 sesiones ("menos de 20 sesiones"). **Sharpe:** `media ÷ desviación × √252`; no disponible si no hay volatilidad o es 0 ("volatilidad nula"). **Calmar:** `anualizada ÷ |drawdown|`; no aplicable si la anualizada no lo es ("periodo inferior a un año") o sin drawdown ("sin drawdown").
- **Exposición:** media, sobre todas las sesiones del periodo, de la fracción del valor invertida en acciones al cierre. En una simulación es `Σ cantidad × cierre ÷ V_t`; en la cartera real, que no tiene efectivo, es 1 en las sesiones con alguna posición abierta y 0 en el resto.
- **Operaciones:** en una simulación, las compras y ventas ejecutadas; en la cartera real, una compra por posición y una venta por posición cerrada.
- La TWR, la anualizada y la curva de la cartera real salen de `calcular_twr`/`curva_base_100` (BE-03), así que coinciden con el endpoint de la TWR.

### B6. Comparativa, ordenación y mejoras (`domain/comparativa.py`)

- **Filas:** `real`, las estrategias del catálogo (en el orden del catálogo) y las líneas base (`buy-hold` y el ticker del índice, si está disponible).
- **Ordenación:** `twr` ordena por TWR anualizada (o acumulada si `D < 365` para todas las filas) de mayor a menor; `sharpe` y `calmar`, de mayor a menor; `drawdown`, del menos al más negativo. Las filas sin valor van al final y, si **ninguna** tiene valor para el criterio, se usa `twr` y `orden_aplicado` lo indica. Los empates conservan el orden de las filas. Un `orden` desconocido es `ParametrosNoValidos("orden", "debe ser uno de: twr, sharpe, calmar, drawdown")` → `400`.
- **Mejoras** (siempre comparando la TWR, con independencia de `orden`; ordenadas de mayor a menor TWR; el índice nunca genera una):
  1. una por cada estrategia o `buy-hold` con TWR mayor que la real: "`{id}` habría obtenido +3,00 pp anualizados" (o "acumulados" si el periodo es inferior a un año), y si es una estrategia y queda por debajo de `buy-hold`, se añade ", pero queda 1,00 pp por debajo de comprar y mantener";
  2. una por cada posición cerrada con ganancia como Short-Term vendida en los 30 días anteriores a cumplir más de un año de tenencia (`venta ≥ primer_dia_long_term − 30`, con `primer_dia_long_term = aniversario + 1 día`): "se vendió con ganancia el 2024-12-20 como Short-Term; mantenida hasta el 2025-01-11 habría tributado como Long-Term (ganancia afectada: 1.234,56 USD)". Reutiliza `aniversario` y `plusvalia` de `domain/posiciones.py`;
  3. una por las compras reales hechas mientras la estrategia seleccionada emitía Venta, con su resultado agregado: "3 compras se hicieron mientras rsi emitía Venta; su resultado conjunto es −450,00 USD". La señal de una compra es la de la **última sesión anterior a la fecha de compra**, para no usar el cierre del propio día (que aún no se conocía). Solo con estrategia seleccionada. El resultado de una compra abierta usa el último cierre sin ajustar y el de una cerrada, el precio de venta, como en la Watchlist.
- Los importes y puntos van con coma decimal y punto de millares, formateados a mano: no depende de la configuración regional del servidor.
- **Sesgo de selección:** `aviso_sesgo.mensaje` fijo y, por ticker cuya primera compra real es posterior a la primera compra de la cartera, `{ticker, inicio_simulacion, primera_compra}` en orden alfabético.

- **Alternativa descartada:** generar las mejoras en el frontend. La spec y el contrato las devuelven como texto en lenguaje claro y BE-06 y la pantalla deben mostrar lo mismo.
- **Sacrificio:** el texto de las mejoras queda en español en el backend; si el producto se traduce, hará falta un catálogo de mensajes.

### B7. Contrato HTTP

- `POST /api/backtests` en `routers/backtests.py`, cuerpo **opcional** con `estrategia`, `parametros` (`{nombre: entero}`) y `orden` (por defecto `twr`), con `extra="forbid"` para que `comision` sea `400` con `ubicacion: cuerpo`. `parametros` sin `estrategia` es `400`.
- **`buy-hold` como estrategia seleccionada** → `404` con el motivo "es una línea base, no una estrategia del catálogo" (un error de dominio propio que reutiliza el `404`).
- Respuesta según la sección 4 del readme: `cartera_real {metricas, curva}`, `estrategias [{id, seleccionada, parametros, metricas, curva, operaciones}]`, `lineas_base [{id, tipo, disponible, motivo, metricas, curva}]`, `comparativa`, `orden_aplicado`, `aviso_sesgo` y `mejoras`. Proporciones a 6 decimales, importes a 2 y Sharpe y Calmar a 2; `Decimal` hasta serializar.
- `422` (`TickersSinHistorico`) y `409` (`CarteraNoImportada` o `SinSesionesValoradas`), `503` ya mapeados; el delta de la spec fija los dos primeros.

### B8. Tests

- **Unitarios (dominio):** los ejemplos de la spec, uno por escenario, con `Decimal` exactos: 3,0; −25 %; 2.500 USD por ticker; 10.000 USD de capital a coste; compra a 101; calentamiento; 20 acciones de `AAPL` y de `SPY`; 16,29 %; 0,79; 0,48; exposición 60 % y 80 %; 3 compras y 2 ventas; órdenes por Sharpe y drawdown; propuestas +3,00 pp, "1,00 pp por debajo", 2025-01-11 y −450 USD. Cobertura del 100 % de los tres módulos.
- **Propiedad:** invariancia de prefijo con series aleatorias reproducibles.
- **Caso de uso:** con dobles, el orden de errores, que se pide un único rango con el calentamiento máximo, el índice caído o sin datos y que la TWR de la cartera real coincide con la de `calcular_twr`.
- **Integración (ruta):** la app real con el reloj fijo y un proveedor de dobles; un test por escenario de `[BE-05]`, incluidos `Cliente sin navegador` y `Campo no admitido en el cuerpo` de `seguridad-api`, y el `429` en la undécima petición.

## Implicaciones de seguridad

| Riesgo | Mitigación |
|---|---|
| Operación cara (varias simulaciones por petición) | Límite de 10 por minuto ya activo (SEC-01); se prueba con la ruta real |
| CSRF | `Origin`/`Sec-Fetch-Site` en el `POST`, ya activo; se prueba el cliente sin navegador (aceptado) |
| Cuerpo como entrada no confiable | `extra="forbid"`, enteros acotados por el catálogo y `orden` de un conjunto cerrado; los errores nombran el campo y no repiten el valor |
| Texto de terceros | `ProveedorNoDisponible` con motivo fijo; las mejoras se construyen con tickers del XLSX ya validados (`^[A-Z.\-]{1,10}$`) y números |
| Cálculo caro con 10.000 filas | Sesiones × tickers, no sesiones × posiciones (B4); tope de 5 s en un test de carga |

## Risks / Trade-offs

- **[Riesgo] Un split durante la tenencia falsea la cartera real** (la cantidad no se ajusta) mientras las simulaciones usan precios ajustados → limitación documentada en la sección 1.2.
- **[Riesgo] La primera petición con la caché vacía descarga todo el histórico más el calentamiento (hasta 400 sesiones)** → una vez por ticker; después sirve la caché 6 horas.
- **[Sacrificio] La curva de las simulaciones empieza una sesión después que la real** (B2).
- **[Riesgo] Una compra en una sesión sin barras de su ticker** se ejecuta en la siguiente sesión de ese ticker; con un ticker ilíquido la entrada puede retrasarse varios días → coherente con cómo la TWR asigna los flujos.
- **[Riesgo] Decisión de la compra contra la señal** (señal de la sesión anterior) → está documentada y probada; el texto de la spec no fija la sesión.

## Migration Plan

1. Sin cambios de esquema ni dependencias. Se despliega con `docker compose up --build`.
2. Regenerar `esquema.ts` y `openapi.json` (`npm run tipos`) en el mismo commit; el job `frontend` lo comprueba.
3. **Rollback:** revertir el commit. El endpoint no escribe nada salvo la caché de precios.
