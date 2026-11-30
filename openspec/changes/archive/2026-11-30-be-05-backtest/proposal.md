# Proposal: be-05-backtest

## Why

Con la TWR (BE-03) y los indicadores y estrategias (BE-04) ya se puede decir cuánto rinde la cartera y qué señal emite cada estrategia hoy, pero no qué habría pasado de haber seguido una estrategia desde el principio. El backtest responde a esa pregunta (HU-4), compara con las operaciones reales y con dos líneas base, y genera las propuestas de mejora. Es el último ticket de backend del backtesting y desbloquea FE-04.

Cubre el **ticket BE-05** (8 SP, backlog de la sección 6 del readme), feature **F4** e historia **HU-4**. Es solo backend: la sección de backtesting en pantalla llega con FE-04.

## What Changes

- **Métricas** como funciones puras en `Decimal`: máximo drawdown, métricas de las posiciones cerradas (aciertos, ganancia y pérdida medias, factor de beneficio, duración media), volatilidad anualizada, Sharpe, Calmar, exposición y recuento de operaciones.
- **Motor de simulación** sin sesgo de anticipación: señal con el cierre de la sesión, operación a la apertura de la siguiente; capital inicial a coste de compra repartido a partes iguales; solo posiciones largas, con fracciones y sin comisiones.
- **Líneas base** `buy-hold` e índice de referencia, simuladas con el mismo motor mediante una señal constante.
- **Comparativa** ordenada por `twr`, `sharpe`, `calmar` o `drawdown`, **propuestas de mejora** y **aviso de sesgo de selección**.
- **`POST /api/backtests`** (cuerpo opcional con `estrategia`, `parametros` y `orden`): `200` con cartera real, estrategias, líneas base, comparativa, orden aplicado, aviso de sesgo y mejoras; `400`, `404`, `409`, `422` y `503` según la sección 4 del readme. El límite de 10 por minuto y la comprobación de `Origin` ya existen (SEC-01) y se prueban aquí con la ruta real.
- **Dos casos de datos nuevos en la spec** (ver el delta): `422` por tickers sin histórico y `409` si no hay sesiones cerradas que valorar, igual que en la TWR.
- **Quitar el bloque `[BE-05]`** de `backend/tests/escenarios_pendientes.toml` (incluye dos escenarios de `seguridad-api`) y actualizar el readme.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `backtesting`: se añade "Datos de la cartera insuficientes para el backtest". El resto de requisitos de backend (métricas de las operaciones reales, simulación, métricas de las simulaciones, comparativa, mejoras, HTTP, líneas base, volatilidad, Sharpe, Calmar, exposición, operaciones, ordenación y sesgo) ya están en la spec y este change los implementa sin cambiarlos; los de pantalla ("Sección de backtesting en pantalla" y "Métricas de riesgo en pantalla") quedan para FE-04.

## Fuera de alcance

- **La sección de backtesting en pantalla** (FE-04): tabla, curvas, leyenda, propuestas y operaciones simuladas.
- **Comisiones, deslizamiento, posiciones cortas y órdenes limitadas:** fuera del MVP; un campo `comision` en el cuerpo es un `400`.
- **Dividendos y splits de la cartera:** los indicadores y el backtest usan OHLC ajustado por splits, pero la cantidad del XLSX no se ajusta; un split durante la tenencia falsea el resultado real (sección 1.2 del readme).
- **Optimizar parámetros de las estrategias:** se simulan los que pide la petición o los por defecto.
- **Caché de resultados:** no se cachean los backtests (sección 3 del readme); con un solo usuario recalcular es barato.
- **El ATR y las recomendaciones** (BE-06).

## Impact

- **Backend:** `app/domain/metricas.py`, `app/domain/backtest.py` y `app/domain/comparativa.py` (nuevos) con modelos en `modelos.py`; `app/application/ejecutar_backtest.py`; `app/api/routers/backtests.py`; `errores.py` (línea base como estrategia y `orden` no válido) y `dependencias.py`.
- **Contrato:** el OpenAPI gana `POST /api/backtests`; hay que regenerar los tipos del frontend en el mismo commit.
- **Tests:** unitarios del dominio con los ejemplos numéricos de la spec, de invariancia de prefijo, del caso de uso e integración por HTTP.
- **Sin cambios** de esquema, dependencias ni Docker.
