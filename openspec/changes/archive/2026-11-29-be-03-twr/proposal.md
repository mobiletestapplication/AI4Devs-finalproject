# Proposal: be-03-twr

## Why

Tras BE-02 (precios en caché) y BE-07 (posiciones valoradas) ya se puede ver cuánto gana cada posición, pero no cuánto rinde la cartera en conjunto ni frente al mercado: la TWR es la medida que no depende del momento ni del importe de las aportaciones. Además, BE-05 (backtesting) compara la cartera real con las estrategias usando exactamente este cálculo, y FE-02 (panel de rentabilidad) necesita el endpoint. Hay que construirlo ahora, antes del backtesting.

Cubre el **ticket BE-03** (backlog de la sección 6 del readme), feature **F2** e historia **HU-2**. Es solo backend: el panel llega con FE-02 (Entrega 3).

## What Changes

- **Dominio puro `rentabilidad`:** flujos de caja (compra = aportación, venta = retirada; un flujo en día sin sesión pasa a la primera sesión posterior), valoración diaria, rentabilidad diaria con exclusión de las sesiones sin inversión, TWR acumulada y anualizada, TWR mensual y por semana ISO con marcas de parcial y sin inversión, curva base 100, y TWR del índice de referencia en las mismas sesiones con su diferencia.
- **Caso de uso `consultar_twr`:** lee la cartera vigente, pide precios de todos sus tickers y, aparte, los del índice (`BENCHMARK_TICKER`, `SPY` por defecto); si faltan solo los del índice, devuelve la TWR de la cartera con el motivo.
- **`GET /api/cartera/rentabilidad/twr`:** `200` con el contrato de la sección 4 del readme; `409` sin cartera; `422` con los tickers sin histórico; `503` con `Retry-After` si el proveedor falla y la caché no cubre el rango; `500` genérico ante un error imprevisto.
- **Un caso límite nuevo en la spec:** una cartera cuyas compras son posteriores a la última sesión cerrada no tiene sesiones que valorar y responde `409` (ver el delta).
- **Quitar el bloque `[BE-03]`** de `backend/tests/escenarios_pendientes.toml` y actualizar el readme (sección 2.2: el cálculo es `Decimal`, no pandas).

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `rentabilidad-twr`: se añade el requisito "Cartera sin sesiones valoradas". El resto de requisitos de backend (flujos, valoración, rentabilidad, TWR, periodos, HTTP, días sin sesión, índice y curva) ya están en la spec y este change los implementa sin cambiarlos; "Panel de rentabilidad en pantalla" queda para FE-02.

## Fuera de alcance

- **El panel de rentabilidad en pantalla** (FE-02, Entrega 3): barras, tabla, selector Mensual/Semanal y curvas.
- **El backtesting** (BE-05), que reutilizará las funciones puras de este change pero con flujos simulados.
- **Splits y dividendos:** la valoración usa el cierre sin ajustar contra precios del XLSX sin ajustar; un split durante la tenencia falsea el resultado, como documenta la sección 1.2 del readme. No se mitiga en el MVP.
- **Festivos de mercado en la marca de parcial:** se usan los días laborables (lunes a viernes), no un calendario bursátil.
- **Paginar o limitar** el endpoint: es de solo lectura sobre la caché y queda sin límite de peticiones, como fija `seguridad-api`.

## Impact

- **Backend:** `app/domain/rentabilidad.py` (nuevo) y modelos en `app/domain/modelos.py`; `app/application/consultar_twr.py` (nuevo); `app/domain/errores.py` y `app/api/errores.py` (409); `app/api/routers/` con la ruta y su respuesta; `api/dependencias.py` (índice de referencia).
- **Contrato:** el OpenAPI gana la ruta y sus esquemas, así que hay que regenerar los tipos del frontend (`npm run tipos`) en el mismo commit.
- **Tests:** unitarios del dominio con los ejemplos numéricos de la spec, del caso de uso con dobles e integración por HTTP.
- **Sin cambios** de esquema de base de datos ni dependencias.
