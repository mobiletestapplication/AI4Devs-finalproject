# Design

## Context

Ver proposal.md (Why). Estado de partida:

- **Posiciones (BE-01b y BE-07):** `RepositorioCartera.posiciones_vigentes()` devuelve `NuevaPosicion` (ticker, fechas, cantidad y precios en `Decimal`), abiertas y cerradas, en el orden del fichero. Un caso de uso devuelve `[]` si no hay cartera; BE-03 tiene que distinguir ese caso (`409`).
- **Precios (BE-02):** `ServicioMercado.obtener(tickers, primera_compra, sesiones_calentamiento)` devuelve `DatosMercado` con, por ticker, barras con `cierre` (ajustado por splits) y `cierre_sin_ajustar`, ya sin la barra del día en curso, además de `sin_historico` y `desactualizada`. Lanza `ProveedorNoDisponible` si falla y la caché no cubre el rango. `calendario()` y `alinear()` (dominio) ya dan la unión de fechas y el relleno con el cierre anterior.
- **Errores HTTP:** `TickersSinHistorico` → `422` y `ProveedorNoDisponible` → `503` con `Retry-After` ya están mapeados; no existe todavía un `409`.
- **Ajustes:** `Ajustes.benchmark_ticker` (`SPY` por defecto) ya existe y nadie lo usa.
- **Fijado por la spec y la sección 3.2 del readme:** las fórmulas de rentabilidad diaria, TWR, anualizada, curva base 100 y TWR del índice, y el contrato JSON de la sección 4.

## Goals / Non-Goals

**Goals:**
- Que todo el cálculo sea una función pura, sin I/O, reutilizable por BE-05 (backtesting) con flujos simulados.
- Que los ejemplos numéricos de la spec (10 % y −10 % → −1 %; 4,55 %; 1,82 %; 21 % → 10 % anual en dos años) salgan exactos.
- Que un fallo del índice no impida devolver la TWR de la cartera.

**Non-Goals:**
- Calendario bursátil con festivos. Una sesión es una fecha con datos de algún ticker de la cartera.
- Ajustar la valoración por splits (limitación documentada del MVP).

## Decisions

### T1. Piezas y flujo

```mermaid
flowchart LR
    R["GET /api/cartera/rentabilidad/twr"] --> U["consultar_twr(repositorio, mercado, reloj, benchmark)"]
    U --> P[[RepositorioCartera]]
    U --> M1["ServicioMercado.obtener<br/>(todos los tickers, primera compra, 0 sesiones)"]
    U --> M2["ServicioMercado.obtener<br/>([índice], primera compra, 5 sesiones)"]
    U --> D["domain/rentabilidad.py<br/>calcular_twr(posiciones, series, serie_indice)"]
    D --> J["200 · TwrCartera"]
    M1 -. "TickersSinHistorico → 422<br/>ProveedorNoDisponible → 503" .-> R
    M2 -. "falla → índice vacío + motivo" .-> D
    P -. "sin cartera → 409" .-> R
```

`consultar_twr`:
1. lee la cartera vigente; si está vacía, lanza `CarteraNoImportada` (`409`);
2. pide los precios de **todos** los tickers (abiertos y cerrados) desde la primera compra, sin calentamiento; si alguno viene en `sin_historico`, lanza `TickersSinHistorico` con todos ellos (`422`); `ProveedorNoDisponible` se propaga (`503`);
3. pide el índice en una llamada aparte, con **5 sesiones de calentamiento** para tener el cierre anterior a la primera sesión incluida (el rango son ⌈sesiones × 1,5⌉ días naturales: con 1 sesión serían 2 días y un lunes no alcanzaría el viernes anterior, y con 5 son 8, que cubren un fin de semana largo); si falla o no tiene datos, sigue sin índice y con el motivo (T7);
4. llama a `calcular_twr`; si no hay ninguna sesión incluida, lanza `SinSesionesValoradas` (`409`, T3).

- **Alternativa descartada:** pedir cartera e índice en una sola llamada. Un fallo del índice (por ejemplo un símbolo bloqueado) haría caer `503` en toda la respuesta, y la spec pide devolver la TWR de la cartera igualmente.

### T2. `Decimal` en todo el cálculo, sin pandas

Flujos, valores, rentabilidades y TWR se calculan en `Decimal` con precisión de 28 dígitos y se redondean solo al serializar (6 decimales para proporciones). La anualizada usa `(1 + twr) ** (Decimal(365) / D)`, que `Decimal` resuelve con exponente fraccionario.

- **Desviación del readme:** la sección 2.2 anota "pandas (float64)" para el dominio TWR. Se descarta para mantener la regla del proyecto (importes exactos, nunca `float`), dejar el dominio sin dependencias y que los ejemplos de la spec salgan exactos (4,55 %, 1,82 %). El coste es de rendimiento y se acota en T4. El readme se corrige al aplicar.
- **Alternativa descartada:** `float64` con pandas. Más corto, pero `0.1 + 0.2` en importes y comparaciones con tolerancia en cada test.

### T3. Calendario y asignación de flujos

- **Sesiones:** `calendario()` sobre las series de los tickers de la cartera (unión de fechas con datos), **hasta la última sesión cerrada** que ya devuelve el servicio.
- **Asignación:** una compra o venta se asigna a la primera sesión con fecha ≥ la del flujo. Compra en sábado → lunes; venta en domingo → lunes; festivo → siguiente sesión con datos. Un flujo posterior a la última sesión (compra de hoy antes del cierre) no tiene sesión y se **ignora**.
- **Sin sesión incluida:** si tras asignar no queda ninguna sesión con denominador > 0, no se puede dar una TWR. Se lanza `SinSesionesValoradas` → `409` con "no hay sesiones de mercado cerradas que valorar". Esto es el delta de la spec.
- **Alternativa descartada:** devolver `200` con TWR 0. Un 0 % parece un resultado y no lo es.

### T4. Valoración diaria

Para cada sesión `t`, `V_t = Σ cantidad × cierre_sin_ajustar` de las posiciones **abiertas al terminar ese día**: ya compradas (sesión de compra ≤ t) y no vendidas (sesión de venta > t o sin venta). La sesión de venta ya no valora la posición (su valor sale como retirada `S_t`).

- **Cierre sin ajustar** para la cartera, porque el precio de compra y venta del XLSX es sin ajustar (decisión de BE-07). El índice usa el `cierre` ajustado por splits, porque ahí no hay precios de entrada y un split no debe verse como una caída.
- **Hueco de un ticker en una sesión intermedia:** `alinear()` usa el último cierre anterior (escenario "Cierre ausente en una sesión").
- **Coste:** se avanza por sesiones con la cantidad neta viva por ticker (un diccionario que solo cambia en las sesiones con flujos), así que el trabajo es sesiones × tickers y no sesiones × posiciones. Con 10.000 posiciones y ~1.000 sesiones, la versión ingenua haría 10 millones de multiplicaciones `Decimal`.
- **Alternativa descartada:** recorrer todas las posiciones en cada sesión. Es el cálculo más obvio y tarda segundos con el límite de 10.000 filas.

### T5. Rentabilidad diaria, TWR y anualizada

- `r_t = (V_t + S_t − V_{t−1} − B_t) ÷ (V_{t−1} + B_t)`; se **excluye** la sesión si el denominador es 0. `V_{t−1}` es el valor de la sesión anterior del calendario (0 antes de la primera).
- `twr = Π(1 + r_t) − 1` sobre las sesiones incluidas.
- `fecha_inicio` es la fecha de la **primera compra** (la del XLSX, aunque caiga en fin de semana) y `fecha_fin` la última sesión incluida. `D = fecha_fin − fecha_inicio` en días naturales.
- `anualizada = (1 + twr) ** (365 / D) − 1` si `D ≥ 365`; si no, `null` con el motivo "periodo inferior a un año".

### T6. Periodos mensual y semanal

- Cada sesión incluida cae en un mes `AAAA-MM` y en una semana ISO `AAAA-Www` (con `isocalendar`, no el año natural: el 2024-12-30 es `2025-W01`). La TWR del periodo encadena las `r_t` de sus sesiones incluidas.
- Se generan todos los periodos entre el de la primera y el de la última sesión incluida. Uno sin ninguna sesión incluida es **sin inversión**: `twr = null`, `sin_inversion = true`.
- **Parcial:** solo el primer y el último periodo pueden serlo. El primero lo es si su primera sesión incluida es posterior al primer día laborable del periodo; el último, si su última sesión incluida es anterior al último día laborable. Laborable = lunes a viernes. Así una cartera que empieza el lunes 3 de marzo no tiene marzo parcial aunque el 1 fuera sábado, y un viernes cierra la semana.
- **Alternativa descartada:** calendario bursátil con festivos. Obliga a otra fuente de datos; el error (una semana con festivo en viernes marcada como parcial) es cosmético.

### T7. Índice de referencia y degradación

- `r_t(indice) = cierre_t ÷ cierre_{t−1} − 1` solo en las sesiones incluidas de la cartera, con `cierre_{t−1}` el del día anterior **del calendario de la cartera** (rellenado con `alinear` si el índice no cotizó ese día). Por eso se pide con 5 sesiones de calentamiento (T1): la primera sesión incluida necesita el cierre anterior.
- Misma TWR acumulada, anualizada, mensual y semanal, y la misma curva, con las mismas sesiones incluidas. La **diferencia** es `twr_cartera − twr_indice` como proporción (la pantalla la muestra en pp); en un periodo sin inversión, `null`.
- **Degradación:** si `obtener` del índice lanza `ProveedorNoDisponible` o devuelve el índice sin histórico, `indice`, `curva_indice` y los campos de índice de los periodos van a `null` y `motivo_indice` vale "datos del índice de referencia no disponibles". Sin índice, `twr_anualizada` de la cartera no cambia.
- El ticker del índice sale de `Ajustes.benchmark_ticker`, que se normaliza como el resto de tickers.

### T8. Contrato HTTP y errores

- Ruta `GET /api/cartera/rentabilidad/twr` en el router de cartera, con modelos Pydantic de respuesta (`TwrRespuesta`, `Periodo`, `PuntoCurva`, `ResumenIndice`) que reproducen el esquema de la sección 4. Proporciones con `Decimal` serializado a `float` con 6 decimales (`0.210000` es `0.21`); la curva con 6 decimales también.
- **Errores nuevos:** `CarteraNoImportada` y `SinSesionesValoradas` (dominio, `ErrorDeDominio`) → `409` en `ERRORES_DE_DOMINIO`, con motivo fijo y sin repetir datos de la petición (`seguridad-api`).
- `TickersSinHistorico` → `422` y `ProveedorNoDisponible` → `503` ya existen. Una excepción no prevista cae en el manejador genérico: `500` con identificador de incidencia y sin traza, que se prueba con una excepción forzada en el cálculo.
- **Alternativa descartada:** `404` sin cartera. La sección 4 ya fija `409` para este caso en los endpoints que dependen de ella.

### T9. Tests

- **Unitarios del dominio:** los ejemplos de la spec, uno por escenario, con `Decimal` exactos: 10 %, −10 %, 4,55 %, 1,82 %, −1 %, 21 % neutral frente a aportaciones, 21 % en 730 días → 10 %, 200 días → no aplicable, compra en sábado, venta en domingo, festivo, febrero sin inversión (cartera e índice), `2024-12-30` en `2025-W01`, curva 110 y 99 con sesión excluida repetida, y diferencia +11 pp. Cobertura del 100 % de `domain/rentabilidad.py`.
- **Unitarios del caso de uso:** con dobles de repositorio, mercado y reloj: sin cartera, ticker sin histórico (con todos los afectados), proveedor caído, índice caído, sin sesiones, y que el índice se pide con 5 sesiones de calentamiento.
- **Integración (ruta):** la app real con PostgreSQL, el reloj fijo y el proveedor de ficheros; un test por escenario de `[BE-03]`, marcado con su identificador, incluidos los `409`, `422`, `503`, el índice sin datos y la excepción no controlada de `seguridad-api`.

## Implicaciones de seguridad

| Riesgo | Mitigación |
|---|---|
| Datos del proveedor manipulados | Las barras pasan por `validar_barras` en BE-02; aquí un cierre no positivo no puede llegar |
| Texto de terceros en la respuesta | Motivos fijos; ningún valor de la petición ni del proveedor se repite en los errores |
| Cálculo caro con 10.000 filas | Acotado por T4 (sesiones × tickers); el endpoint es de solo lectura sobre la caché |
| Fallo interno | `500` genérico con identificador de incidencia, sin traza |

## Risks / Trade-offs

- **[Riesgo] Un split durante la tenencia falsea la valoración**, porque la cantidad del XLSX no se ajusta → limitación documentada de la sección 1.2; no se mitiga en el MVP.
- **[Sacrificio] La primera consulta con la caché vacía descarga el histórico** de todos los tickers desde la primera compra, y el de BE-07 ya cubre solo los abiertos; los cerrados se piden aquí. Después sirve la caché durante 6 horas.
- **[Riesgo] Marca de parcial con festivos:** una semana que termina en un viernes festivo se marca parcial sin serlo → cosmético; se documenta en T6.
- **[Riesgo] Precisión de `Decimal ** fracción`** → la anualizada se compara en los tests con tolerancia de 1e-12 y se redondea a 6 decimales al serializar.

## Migration Plan

1. Sin cambios de esquema ni dependencias. Se despliega con `docker compose up --build`.
2. Regenerar `esquema.ts` y `openapi.json` (`npm run tipos`) en el mismo commit; el job `frontend` del CI lo comprueba.
3. **Rollback:** revertir el commit. El endpoint no escribe nada salvo la caché de precios, que se puede vaciar sin pérdida.
