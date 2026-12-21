# Design

## Context

Ver proposal.md (Why). Estado de partida, comprobado en el código:

- **Señales (BE-04):** `consultar_senales` ya devuelve por ticker con posición abierta la señal, la intensidad (0-100), los `valores` del indicador, `fecha_sesion` y `desde` (primera sesión de la racha). `evaluar_serie` y `desde_cuando` son funciones puras; `minimo_sesiones` da el calentamiento (114 para RSI(14), 100 para cruce 20/100).
- **ATR:** el puerto `IndicadoresTecnicos.atr(maximos, minimos, cierres, periodo)` existe y lo implementa el adaptador TA-Lib, pero ningún caso de uso lo llama. Necesita 14 + 100 = 114 sesiones (`minimo_sesiones_wilder`). Devuelve `float`.
- **Posiciones (BE-07):** `NuevaPosicion` trae `fecha_compra`, `cantidad`, `precio_compra`, `fecha_venta` y `precio_venta` en `Decimal`; `aniversario` y `plusvalia` están en `domain/posiciones.py`. La mejora "Venta cercana a Long-Term" del backtest (`comparativa.py`, `DIAS_HASTA_LONG_TERM = 30`) usa la misma regla que el aviso fiscal de la spec.
- **Precios (BE-02):** `ServicioMercado.obtener(tickers, desde, calentamiento)` devuelve `BarraDiaria` con OHLC ajustado y `cierre_sin_ajustar`. El precio de referencia del proyecto es el último `cierre_sin_ajustar` (sección 2.2 del readme), el mismo que usa la Watchlist.
- **Frontend:** la pestaña usa `VistaPendiente`. La estrategia y sus parámetros se comparten desde `shared/estrategia` (contexto y catálogo) y las consultas cuelgan de `['cartera']` para que una importación las invalide.

## Goals / Non-Goals

**Goals:**
- Que la selección, los niveles, la cantidad y los avisos sean funciones puras en `Decimal` que reproduzcan exactos los ejemplos de la spec (96/106 USD, 25 y 10 acciones, 15 acciones, 2025-11-16, 2025-04-03).
- Reutilizar BE-04 y la regla fiscal de BE-05 sin duplicarlas.
- Una pantalla que no recalcule en el cliente: todo viene de `GET /api/recomendaciones`.

**Non-Goals:**
- Cambiar el comportamiento de las señales, las estrategias o el backtest.
- Un calendario bursátil: una sesión es una fecha con barra, como en BE-05.

## Decisions

### R1. Piezas y flujo

```mermaid
flowchart LR
    API["GET /api/recomendaciones"] --> U["recomendar_operaciones(...)"]
    U --> P[[RepositorioCartera]]
    U --> M[["ServicioMercado.obtener<br/>(tickers abiertos, calentamiento max(estrategia, 114))"]]
    U --> S["evaluar_serie + desde_cuando<br/>(domain/estrategias, BE-04)"]
    U --> A["IndicadoresTecnicos.atr"]
    S & A --> D["domain/recomendaciones.py<br/>candidatas, niveles, cantidad, avisos"]
    P --> D
    D --> J["200 · ResultadoRecomendaciones"]
```

`recomendar_operaciones` valida en este orden: estrategia (`404`), parámetros de la estrategia, `riesgo` y `antiguedad_max` (`400`), cartera (`409`) y proveedor (`503`, se propaga). Es el mismo orden que `consultar_senales`. No se reutiliza `consultar_senales` entero: esa función descarta las series, y aquí hacen falta las barras para el ATR, la antigüedad y el último cierre. Se extrae la parte común (pedir barras y evaluar) para no pedir dos veces; la API de señales no cambia.

*Alternativa descartada:* llamar a `consultar_senales` y pedir las barras otra vez para el ATR. Duplica la lectura de la caché y puede dar una sesión distinta en cada llamada.

### R2. Una sola lectura de barras, con calentamiento para el ATR

Se piden las barras de los tickers con posición abierta con calentamiento `max(minimo_sesiones(estrategia, parámetros), 114)`. Con `cruce-medias` de 20/100 el mínimo de la estrategia es 100 y el ATR manda; sin este máximo el escenario "Compra sin ATR suficiente" (105 sesiones) no se reproduciría.

### R3. Importes en `Decimal`; el ATR se convierte en la frontera

El puerto devuelve `float`. El caso de uso convierte el último ATR con `Decimal(str(valor))` y lo cuantiza a 6 decimales (como los precios) **antes** de entrar al dominio, que solo trabaja en `Decimal`. Stop-loss `precio − 2 × ATR` y objetivo `precio + 3 × ATR` se cuantizan a 2 decimales (`ROUND_HALF_UP`, igual que el resto de importes de la API; se confirma con `domain/metricas.py` en la primera tarea). La cantidad es `floor(valor_cartera × riesgo/100 ÷ (precio − stop))`, con `riesgo` como `Decimal` (el parámetro HTTP se recibe como `Decimal`, no `float`).

*Alternativa descartada:* calcular niveles en `float` y convertir al final. Rompe la regla "nunca float" y los ejemplos exactos (96 USD) podrían salir como 95,99999.

### R4. Precio de referencia, valor de cartera y sesión usada

- Precio de referencia = último `cierre_sin_ajustar` del ticker. El ATR se calcula sobre OHLC ajustado (el puerto lo exige). Sin splits en el MVP los dos coinciden; con un split reciente el stop-loss se desajustaría. Está en "Riesgos".
- Valor de la cartera = suma de `cantidad × último cierre` de las posiciones abiertas con barras. Un ticker sin barras no suma (y tampoco puede ser candidato).
- `fecha_sesion` de la respuesta = la sesión más reciente entre los tickers con datos; cada operación lleva la suya. El aviso fiscal y el de wash sale se evalúan contra la sesión **de esa operación**, no contra la fecha de hoy, para que el resultado no cambie de un día para otro con el mismo mercado.

### R5. Antigüedad = distancia en barras de la serie del ticker

`antiguedad_sesiones` es el número de barras entre la sesión en que empezó la racha (`desde_cuando`) y la última, es decir, la diferencia de índices (0 si empezó en la última). Lunes 2025-03-03 a viernes 2025-03-07 da 4. `nueva = antiguedad ≤ 5`. El filtro `antiguedad_max` se aplica a las candidatas **antes** de ordenar y cortar a 10; sin él no se excluye nada. Una barra que falte en la caché cuenta como sesión que no existió; es lo mismo que asume BE-05.

*Alternativa descartada:* contar días laborables con un calendario. Añade una dependencia y festivos que el proyecto no modela.

### R6. Selección

Candidatas = tickers con señal `Compra` o `Venta`. Las Compra sin ATR de 14 periodos (menos de 114 barras) se excluyen; las Venta no lo necesitan. Después se filtra por antigüedad, se ordena por intensidad descendente y ticker ascendente y se toman 10. La ordenación es total y estable, así que el resultado es determinista.

### R7. Avisos

- **Fiscal (solo Vender):** para cada posición abierta del ticker con ganancia no realizada (`precio de referencia > precio_compra`) y no Long-Term en la sesión, con `(aniversario + 1 día − sesión) ≤ 30`, se avisa con la fecha `aniversario + 1 día`. Si hay varias, se muestra la más próxima. La regla se extrae de `comparativa.py` a una función compartida de `domain/posiciones.py` para que el backtest y las recomendaciones no diverjan.
- **Wash sale (solo Comprar):** entre las posiciones cerradas del ticker con `precio_venta < precio_compra` y `fecha_venta` en `[sesión − 30 días, sesión]`, se toma la venta más reciente: `fecha_venta` y `sin_efecto_desde = fecha_venta + 31 días`.

### R8. Contrato HTTP

`GET /api/recomendaciones?estrategia=…&[parámetros]&riesgo=…&antiguedad_max=…`, con la forma del ejemplo de la sección 4 del readme: `estrategia`, `parametros`, `riesgo`, `antiguedad_max`, `fecha_sesion` y `operaciones[]` con `ticker, tipo, intensidad, precio_referencia, motivo, stop_loss, objetivo, cantidad_sugerida, capital_necesario, peso_cartera, motivo_cantidad, antiguedad_sesiones, nueva, aviso_wash_sale, aviso_fiscal` (más `cantidad` en las ventas). Los campos que no aplican van a `null`. Errores en `application/problem+json`, sin eco del valor recibido (spec `seguridad-api`). La ruta es de lectura y con datos cacheados, así que no entra en el límite de frecuencia de las operaciones caras.

### R9. Frontend

Nueva feature `features/recomendaciones/` con `api.ts`, `consultas.ts` (clave `['cartera','recomendaciones', estrategia, parámetros, riesgo, soloRecientes]`, para que una importación invalide y el cambio de estrategia recalcule), `VistaRecomendaciones.tsx`, `FilaOperacion.tsx` y su CSS autocontenido. Importa de `shared/` y no de otras features. El campo de riesgo valida 0,1-5 en cliente y, si no es válido, muestra el error junto al campo y **no lanza la petición**. El filtro "Solo señales recientes" envía `antiguedad_max=5`. El panel reutiliza las clases de la Watchlist solo a través de `shared/ui`; el CSS de la vista no depende del de otra (lección del desbordamiento de Backtesting).

*Alternativa descartada:* recalcular cantidad y filtros en el cliente a partir de una respuesta fija. Duplicaría la regla financiera en dos lenguajes.

## Huecos de la spec (decisiones que quedan registradas)

| Caso | Decisión | Por qué |
|---|---|---|
| ATR = 0 (precio plano) en una Compra | Se excluye como "sin ATR suficiente"; **ya recogido en la spec** (escenario "Compra con ATR igual a cero") | `precio − stop` sería 0 y la cantidad, una división por cero |
| Valor de cartera 0 | `cantidad_sugerida` 0 con el motivo de la spec | No hay base de riesgo |
| Ticker con barras pero sin posición abierta | No es candidato | La spec limita a posiciones abiertas |
| Varias posiciones con aviso fiscal | Se informa la fecha más próxima | Una sola fecha por icono, como pide el escenario |

El caso del ATR en cero se llevó a la spec con un delta. Si otra de estas decisiones cambia el comportamiento observable de forma que la spec deba decirlo, se propone un delta antes de implementarla.

## Risks / Trade-offs

- **Splits desajustan el stop-loss** (precio sin ajustar, ATR ajustado) → fuera del MVP, documentado en la sección 1.2 del readme; un test deja constancia del caso sin splits.
- **41 escenarios y un panel en un solo change** → dos tandas en `tasks.md` (backend y frontend), con la suite en verde y commit al cerrar cada una; si el tiempo aprieta, la tanda 1 ya es entregable por API.
- **E2E sin compras:** el proveedor de ficheros puede no tener 114 sesiones por ticker → la tarea de E2E comprueba el dataset de `compose.e2e.yaml` y, si falta, lo amplía en el fixture, no en el código.
- **Lectura duplicada de señales y recomendaciones** → comparten la función que pide y evalúa, para que una sesión coincida en ambas pantallas.
- **El texto del motivo depende de la estrategia** ("RSI(14) = 22, por debajo de 30"; para el cruce, las dos medias) → se genera en el dominio con una función por estrategia y se cubre con un test por cada una.

## Open Questions

- Cuantización exacta de stop-loss y objetivo (2 decimales, `ROUND_HALF_UP`): se confirma contra `metricas.py` en la tarea 1.2; no cambia la spec ni el reparto de tareas.
