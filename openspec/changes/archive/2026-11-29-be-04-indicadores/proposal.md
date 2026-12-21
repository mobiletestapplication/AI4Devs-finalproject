# Proposal: be-04-indicadores

## Why

La spec `estrategias-indicador` está escrita pero sin código. Sin indicadores ni estrategias no hay señales (F3), y de ellas dependen el backtesting (BE-05), la selección de estrategia en pantalla (FE-03) y las recomendaciones (BE-06). Es el siguiente ticket de la Entrega 2 y el único que desbloquea a los otros tres.

Cubre el **ticket BE-04** (backlog de la sección 6 del readme), feature **F3** e historia **HU-3**. Es solo backend: el selector, la tabla y el gráfico llegan con FE-03.

## What Changes

- **Puerto `IndicadoresTecnicos`** en el dominio (RSI de Wilder, SMA y ATR de Wilder) y su **adaptador TA-Lib** en `adapters/indicadores/talib.py`. Nueva dependencia `TA-Lib` (wheel binario, sin compilador en Docker) y `talib` prohibido en el dominio por import-linter.
- **Dominio de estrategias:** catálogo (`rsi` y `cruce-medias`) con sus parámetros, validación de rangos y coherencia, reglas de señal, intensidad, histórico mínimo ("Sin datos suficientes"), fecha desde la que se mantiene la señal y cambios de señal.
- **Casos de uso** `consultar_senales` y `consultar_historico`, que piden precios a `ServicioMercado` con el calentamiento que exige la estrategia.
- **Tres endpoints:** `GET /api/estrategias`, `GET /api/estrategias/{id}/senales` y `GET /api/estrategias/{id}/senales/{ticker}/historico`, con `400`, `404`, `409` y `503` según la sección 4 del readme.
- **Errores de dominio nuevos:** `EstrategiaInexistente` y `TickerFueraDeCartera` (`404`), `ParametrosNoValidos` (`400`).
- **Dos requisitos nuevos en la spec** (ver el delta) que fijan lo que el código tiene que decidir y la spec dejaba abierto: los rangos de los parámetros y cuál es la "fecha desde la que se mantiene la señal".
- **Quitar el bloque `[BE-04]`** de `backend/tests/escenarios_pendientes.toml` (incluye cuatro escenarios de `seguridad-api` que necesitaban estas rutas) y actualizar el readme.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `estrategias-indicador`: se añaden "Parámetros admitidos de las estrategias" y "Fecha desde la que se mantiene la señal". El resto de requisitos de backend (catálogo, reglas RSI y de cruce de medias, intensidad, señales actuales, validación, histórico y histórico mínimo) ya están en la spec y este change los implementa sin cambiarlos; los de pantalla ("Selección de estrategia", "Tabla y gráfico de señales") quedan para FE-03.

## Fuera de alcance

- **Selector, tabla y gráfico en pantalla** (FE-03).
- **Backtest** (BE-05) y **recomendaciones** (BE-06): reutilizarán las funciones puras de estrategias y el ATR del puerto, pero aquí el ATR solo se implementa y se prueba, porque ninguna estrategia del catálogo lo usa todavía.
- **Más indicadores** (MACD, Bollinger): el puerto y el catálogo se dejan abiertos, pero no se añaden.
- **Un 422 por ticker sin histórico en las señales:** un ticker sin ninguna barra aparece como "Sin datos suficientes" en lugar de fallar toda la petición.
- **Valores anteriores a la ventana:** "desde" no puede ser anterior a la ventana de datos que se pide (ver el diseño), así que una señal que dura más de un año aparece como mantenida desde el principio de esa ventana.

## Impact

- **Backend:** `app/domain/indicadores/puerto.py` y `app/domain/estrategias/` (catálogo, `rsi.py`, `cruce_medias.py`, señales); `app/adapters/indicadores/talib.py`; `app/application/consultar_senales.py` y `consultar_historico.py`; `app/api/routers/estrategias.py`; `app/domain/errores.py`, `app/api/errores.py` y `app/api/dependencias.py`.
- **Dependencias:** `TA-Lib>=0.6.5` en `pyproject.toml` y `uv.lock`; sin cambios en el Dockerfile (wheel binario).
- **Contrato:** el OpenAPI gana tres rutas; hay que regenerar los tipos del frontend en el mismo commit.
- **Tests:** unitarios del dominio con los ejemplos de la spec, de contrato del adaptador TA-Lib frente a StockCharts y a un oráculo de Wilder, de los casos de uso e integración por HTTP.
- **Sin cambios** de esquema de base de datos.
