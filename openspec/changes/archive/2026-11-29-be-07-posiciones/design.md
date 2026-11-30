# Design

## Context

Ver proposal.md (Why). Estado de partida (hasta BE-02):
- **Cartera (BE-01b):** `RepositorioCarteraSql.sustituir` guarda la importación vigente; no hay lectura. `NuevaPosicion` (fila, ticker, fechas, cantidad y precios en `Decimal`) es el modelo de dominio de una posición.
- **Precios (BE-02):** `ServicioMercado.obtener(tickers, primera_compra, sesiones)` devuelve `DatosMercado` con las dos series por ticker (ya sin la barra del día en curso), `sin_historico` y `desactualizada`, y lanza `ProveedorNoDisponible` si la caché no cubre el rango. Las barras del proveedor ya pasan por `validar_barras` (SEC-01).
- **Composición:** `obtener_servicio_mercado` y `obtener_reloj` en `api/dependencias.py`; `Reloj.hoy()` en Nueva York.
- **Fijado por el readme:**
  - sección 3.2: fórmulas de rendimiento, días de tenencia y ST/LT con el aniversario;
  - sección 4: `200` con lista vacía sin cartera, nunca `503` en este endpoint, y degradación por posición con el motivo.

## Goals / Non-Goals

**Goals:**
- Que el rendimiento se calcule en `Decimal` exacto (2,5 × (120 − 100) = 50 USD) y se redondee solo al serializar.
- Que un ticker sin precio no afecte a las demás posiciones.
- Que el cálculo por posición sea una función pura que BE-08 y BE-03 puedan reutilizar sin pasar por HTTP.

**Non-Goals:**
- Paginación, filtros u ordenación en el servidor.
- Valorar con cotizaciones intradía.

## Decisions

### P1. Piezas y flujo

```mermaid
flowchart LR
    R["GET /api/cartera/posiciones"] --> U["consultar_posiciones(repositorio, servicio, reloj)"]
    U --> P[[RepositorioCartera]] -.-> SQL["posiciones_vigentes()<br/>ORDER BY fila"]
    U --> M["ServicioMercado.obtener<br/>(tickers abiertos, primera compra abierta, 0 sesiones)"]
    U --> K[[Reloj]]
    U --> D["domain/posiciones.py<br/>valorar(posicion, precio, fecha, hoy)"]
    D --> J["200 · lista de PosicionValorada"]
```

`consultar_posiciones`:
1. lee la cartera vigente; si está vacía, devuelve `[]` sin llamar al servicio de mercado;
2. pide precios solo de los tickers con alguna posición **abierta**, desde la primera compra abierta y sin calentamiento;
3. por cada posición, toma el precio de referencia (P2) y llama a `valorar`.

**Alternativa descartada:** pedir solo los últimos días (p. ej. 10). Es una descarga más pequeña, pero un ticker sin cotizaciones recientes se quedaría sin "último cierre disponible", y BE-03 ampliaría la caché hacia atrás con una recarga completa en su primera petición. Pedir desde la primera compra abierta es el mismo rango que usará la TWR, así que la caché ya queda lista para BE-03.

### P2. Precio de referencia y degradación

| Caso | Precio de referencia | Fecha | Motivo |
|---|---|---|---|
| Cerrada | precio de venta | fecha de venta | — |
| Abierta con barras | `cierre_sin_ajustar` de la última barra | fecha de esa barra | — |
| Abierta, ticker en `sin_historico` (o descartadas todas sus barras) | vacío | vacía | "precio no disponible: el proveedor no tiene cotizaciones del ticker" |
| Abierta, `ProveedorNoDisponible` | vacío | vacía | "precio no disponible: datos de mercado no disponibles" |

- **Proveedor caído:** `consultar_posiciones` captura `ProveedorNoDisponible`, que aquí no se traduce a `503` (sección 4). Si la caché cubre el rango, el servicio ya devuelve los datos (`desactualizada`) y no hay excepción.
- **Sin intradía:** la última barra es la de la última sesión cerrada, porque BE-02 descarta la barra del día antes de las 16:15 ET (escenario "Sin cotización intradía").
- **Motivos fijos:** los genera la aplicación y nunca contienen texto del proveedor.

### P3. Dominio puro `posiciones`

- `aniversario(compra)`: el mismo día y mes del año siguiente; el 28 de febrero si la compra fue un 29 de febrero.
- `plusvalia(compra, fin)`: `Long-Term` si `fin > aniversario(compra)`, si no `Short-Term`, con independencia del signo del rendimiento. Ejemplos de la spec:
  - compra 2024-01-10 → Short-Term si se vende el 2025-01-10 y Long-Term el 2025-01-11;
  - compra 2024-02-29 → Short-Term el 2025-02-28 y Long-Term el 2025-03-01;
  - compra 2023-02-28 → Short-Term el 2024-02-28 y Long-Term el 2024-02-29.
- `dias_tenencia = fin − compra`, con `fin` igual a la venta o, si está abierta, a `hoy`.
- `valorar(posicion, precio_referencia, fecha_referencia, hoy, motivo) -> PosicionValorada`:
  - rendimiento en USD `(P_ref − P_compra) × cantidad` y en % `(P_ref ÷ P_compra − 1) × 100`, en `Decimal`;
  - sin precio de referencia, rendimiento vacío; la plusvalía y los días se calculan igual.

`PosicionValorada` (dataclass inmutable en `domain/modelos.py`) lleva la posición, el estado, el precio y la fecha de referencia, los días de tenencia, el rendimiento, la plusvalía y el motivo.

**Alternativa descartada:** `dateutil.relativedelta` para el aniversario. Es una dependencia más, y la regla del 29 de febrero se escribe en tres líneas con `date.replace` y sus pruebas cubren los tres casos.

### P4. Lectura de la cartera vigente
`RepositorioCartera.posiciones_vigentes() -> list[NuevaPosicion]`: `SELECT` de las `POSICION` cuya importación es la que apunta `CARTERA_VIGENTE`, `ORDER BY fila`. Sin fila en `CARTERA_VIGENTE`, la lista vacía. Es una sola consulta con `JOIN`, que aprovecha el índice (`importacion_id`, `ticker`).

### P5. Contrato HTTP

```json
[
  {
    "ticker": "AAPL",
    "estado": "abierta",
    "cantidad": 10,
    "fecha_compra": "2024-03-15",
    "precio_compra": 172.5,
    "fecha_venta": null,
    "precio_venta": null,
    "precio_referencia": 185.2,
    "fecha_referencia": "2025-03-07",
    "dias_tenencia": 357,
    "rendimiento_usd": 127.0,
    "rendimiento_pct": 7.36,
    "plusvalia": "Short-Term",
    "motivo": null
  }
]
```

- **Respuesta:** una lista en el nivel superior, como pide la spec ("responde `200 OK` con una lista vacía"). Con Pydantic, `list[PosicionRespuesta]`.
- **Números:** JSON numéricos, como en los demás ejemplos de la sección 4. Se redondean con `Decimal.quantize(ROUND_HALF_UP)` antes de serializar:
  - rendimiento en USD, a 2 decimales;
  - rendimiento en %, a 2 decimales (porcentaje, como `pnl_no_realizado_pct` del resumen);
  - cantidad y precios, con los 6 decimales guardados y sin ceros a la derecha.
- **`estado`:** `abierta` o `cerrada`.
- **`plusvalia`:** `Short-Term` o `Long-Term`, las etiquetas que muestra la Watchlist.
- **Sin límite de frecuencia:** la ruta no está en `LIMITES` (escenario "Consultas sin límite").

**Alternativa descartada:** devolver los `Decimal` como texto (lo que hace Pydantic por defecto). Es más exacto, pero rompe la coherencia con los ejemplos numéricos del resto de la API. Con 2 decimales en los importes y 6 en los precios, el float de JSON representa los valores sin pérdida visible.

### P6. Tests
- **Unitarios (dominio):** los ejemplos de P3, el rendimiento de 200 USD (20 %), −100 USD (−25 %), 50 USD con 2,5 acciones, y sin precio. Cobertura del 100 % de `domain/posiciones.py`.
- **Unitarios (caso de uso):** con dobles; cartera vacía sin llamar al mercado, solo tickers abiertos, y los cuatro casos de P2.
- **Integración (ruta):** la app real con el repositorio en la transacción del test, el reloj fijo el 2025-03-07 a las 17:00 ET, y `obtener_servicio_mercado` sustituido por un servicio con la caché de la transacción y un proveedor de dobles (que puede devolver barras de otro ticker o fallar). Un test por cada escenario de `[BE-07]`, marcado con su identificador.

## Implicaciones de seguridad

| Riesgo | Mitigación |
|---|---|
| Datos del proveedor manipulados | Las barras pasan por `validar_barras` en BE-02; los cinco escenarios de "Datos del proveedor de mercado como entrada no confiable" se prueban aquí por HTTP |
| Texto de terceros en la respuesta | Motivos fijos de P2; el `ProveedorNoDisponible` no se propaga |
| Consulta frecuente | Es de solo lectura y barata sobre la caché; queda sin límite, como fija la spec |

## Risks / Trade-offs

- **[Sacrificio] La primera consulta con la caché vacía descarga el histórico** desde la primera compra abierta, que puede tardar unos segundos con yfinance. Después, la caché sirve las siguientes durante 6 horas.
- **[Riesgo] Un split durante la tenencia** falsea la valoración, porque la cantidad del XLSX no se ajusta → es la limitación documentada de la sección 1.2; no se mitiga en el MVP.
- **[Riesgo] Floats en JSON** → se redondea antes de serializar y los tests comparan los valores exactos de los escenarios.

## Migration Plan

1. Sin cambios de esquema ni dependencias. Se despliega con `docker compose up --build`.
2. **Rollback:** revertir el commit. El endpoint no escribe nada salvo la caché de precios, que se puede vaciar sin pérdida.
