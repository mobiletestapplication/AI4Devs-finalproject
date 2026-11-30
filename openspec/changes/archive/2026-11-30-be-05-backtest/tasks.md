# Tasks

Ticket BE-05 (8 SP, backlog de la sección 6, Entrega 2), feature F4 e historia HU-4. B1-B8 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario` y cumplen la Definition of Done común de la sección 6 del readme. Es solo backend: la sección en pantalla llega con FE-04.

## 1. Backend: métricas (HU-4)

- [x] 1.1 Añadir `Metricas` y sus modelos a `app/domain/modelos.py` y crear `app/domain/metricas.py` con el máximo drawdown y las métricas de las posiciones cerradas (B5). Verificar con tests unitarios con `Decimal` exactos, sin BD ni red:
  - `backtesting::Métricas de las operaciones reales::Porcentaje de aciertos y factor de beneficio`: +100, +50, −30 y −20 USD → 50 %, 75 USD, −25 USD y 3,0;
  - `backtesting::Métricas de las operaciones reales::Máximo drawdown`: 100, 120, 90 y 130 → −25 %;
  - `backtesting::Métricas de las operaciones reales::Sin posiciones cerradas`: todo no disponible y el resto se calcula;
  - sin pérdidas → factor de beneficio no disponible con "sin pérdidas", y una posición con resultado 0 no cuenta como ganadora ni perdedora;
  - la duración media de las cerradas y una curva que nunca baja → drawdown 0.
- [x] 1.2 Añadir en `metricas.py` la volatilidad, el Sharpe, el Calmar, la exposición y el recuento de operaciones (B5). Verificar con tests unitarios:
  - `backtesting::Volatilidad anualizada::Cálculo de la volatilidad`: ±1 % en 20 sesiones → 1,0260 % diaria y 16,29 %; `::Pocas sesiones`: 12 sesiones → no disponible con "menos de 20 sesiones";
  - `backtesting::Ratio de Sharpe::Cálculo del Sharpe`: media 0,05 % y desviación 1 % en 250 sesiones → 0,79; `::Volatilidad nula`: "volatilidad nula";
  - `backtesting::Ratio de Calmar::Cálculo del Calmar`: 12 % y −25 % → 0,48; `::Sin drawdown`: no aplicable con "sin drawdown"; y con periodo inferior a un año, "periodo inferior a un año";
  - `backtesting::Exposición::Exposición de una estrategia` (60 de 100 sesiones → 60 %) y `::Exposición de la cartera real` (240 de 300 → 80 %);
  - `backtesting::Número de operaciones::Recuento de operaciones`: 3 compras y 2 ventas → 5.
- [x] 1.3 Añadir `metricas_de_la_cartera_real` que combine las de 1.1 y 1.2 con la TWR de BE-03. Verificar con un test que su TWR acumulada y su curva coinciden con `calcular_twr` para la misma cartera.

## 2. Backend: motor de simulación (HU-4)

- [x] 2.1 Crear `app/domain/backtest.py` con el capital inicial a coste y su reparto (B3). Verificar con tests unitarios:
  - `backtesting::Simulación de una estrategia::Reparto del capital`: 10.000 USD y 4 tickers → 2.500 USD cada uno;
  - `backtesting::Simulación de una estrategia::Capital inicial a coste de compra`: A 6.000, B 4.000 y C 5.000 USD → 10.000 USD, sin depender de la revalorización;
  - una venta y una compra el mismo día no duplican el capital, y una cartera con una sola posición.
- [x] 2.2 Añadir en `backtest.py` el motor `simular` y las operaciones simuladas (B2, B4). Verificar con tests unitarios:
  - `backtesting::Simulación de una estrategia::Ejecución sin sesgo de anticipación`: señal Compra con el cierre de la sesión a 100 y apertura siguiente a 101 → compra a 101 con todo el capital asignado;
  - `backtesting::Simulación de una estrategia::Salida de la posición`: Venta → vende todo a la apertura siguiente y el efectivo queda del ticker;
  - `backtesting::Simulación de una estrategia::Mantener`: Mantener y "Sin datos suficientes" no cambian la posición; Compra con posición y Venta sin posición tampoco;
  - la decisión de la última sesión no se ejecuta, una posición abierta al final se valora al último cierre y tiene salida vacía, y el efectivo de un ticker sin barras en la primera sesión espera;
  - **propiedad:** con series aleatorias reproducibles, simular con la serie completa y recortada en el día `d` da las mismas operaciones hasta `d`.
- [x] 2.3 Añadir `simular_estrategia`, que evalúa las señales con `evaluar_serie` sobre las barras con calentamiento y llama a `simular`, y las líneas base `buy-hold` y del índice con la señal constante (B4). Verificar con tests unitarios:
  - `backtesting::Simulación de una estrategia::Calentamiento del indicador`: con 300 sesiones previas el indicador de 200 sesiones está disponible desde el inicio del periodo simulado;
  - `backtesting::Métricas de las estrategias simuladas::Resultado de una simulación`: `rsi` por defecto devuelve métricas, operaciones y curva base 100;
  - `backtesting::Línea base de comprar y mantener::Compra inicial de la línea base`: 10.000 USD, 4 tickers y `AAPL` a 125 USD → 20 acciones; `::Sin operaciones cerradas`: posiciones abiertas y métricas de cerradas no disponibles;
  - `backtesting::Línea base del índice de referencia::Compra del índice`: `SPY` a 500 USD → 20 participaciones; `::Métricas de las líneas base`: mismas métricas y curva que una estrategia;
  - el índice sin barras → línea base no disponible con "datos del índice de referencia no disponibles".

  Verificar también 20 tickers, 1.000 sesiones y 4 simulaciones en menos de 5 segundos.

## 3. Backend: comparativa, mejoras y sesgo (HU-4)

- [x] 3.1 Crear `app/domain/comparativa.py` con la ordenación por criterio (B6). Verificar con tests unitarios:
  - `backtesting::Comparativa de resultados::Periodo inferior a un año`: 200 días → TWR acumulada; `::Líneas base en la comparativa`: 8 %, 6 %, 9 % y 7 % → `buy-hold`, real, `SPY`, `rsi`;
  - `backtesting::Criterio de ordenación de la comparativa::Orden por Sharpe` (0,90, 0,75, 0,60), `::Orden por drawdown` (−12 %, −20 %, −30 %), `::Valor no disponible` (Calmar con periodo corto → TWR acumulada y `orden_aplicado` = `twr`) y `::Criterio no válido` (`beneficio` → `ParametrosNoValidos` con los criterios admitidos);
  - las filas sin valor van al final y los empates conservan el orden de las filas.
- [x] 3.2 Añadir en `comparativa.py` las propuestas de mejora y el aviso de sesgo (B6). Verificar con tests unitarios:
  - `backtesting::Propuestas de mejora::Estrategia que supera a la cartera real`: 8 % y 11 % → "cruce-medias habría obtenido +3,00 pp anualizados";
  - `backtesting::Propuestas de mejora::Estrategia por debajo de comprar y mantener`: 8 %, 11 % y 12 % → las dos mejoras con "queda 1,00 pp por debajo de comprar y mantener";
  - `backtesting::Propuestas de mejora::Venta cercana a Long-Term`: comprada el 2024-01-10 y vendida con ganancia el 2024-12-20 → mantenerla hasta el 2025-01-11 con la ganancia afectada; una venta a 31 días, con pérdida o ya Long-Term no genera mejora;
  - `backtesting::Propuestas de mejora::Compras contra la señal`: 3 compras con la señal anterior en Venta y −450 USD → la mejora con esos datos, y sin estrategia seleccionada no se genera;
  - `backtesting::Propuestas de mejora::Ninguna estrategia mejora a la real` e `::Índice por encima de la cartera real` (el índice nunca genera mejora);
  - `backtesting::Propuestas de mejora::Propuestas independientes del orden` con `orden` `sharpe`;
  - `backtesting::Aviso de sesgo de selección::Ticker comprado más tarde` (`NVDA`) y `::Aviso general`;
  - el formato `1.234,56` y `+3,00` no depende de la configuración regional.

## 4. Backend: caso de uso y errores (HU-4)

- [x] 4.1 Añadir el error de dominio para `buy-hold` como estrategia seleccionada (`404` con motivo propio) y la comprobación de `orden` en `app/domain/errores.py` y `app/api/errores.py` (B6, B7). Verificar con tests unitarios del manejador: `404` y `400` con `application/problem+json`, el nombre del campo y el valor de la petición ausente.
- [x] 4.2 Crear `app/application/ejecutar_backtest.py` (B1). Verificar con tests unitarios con dobles de repositorio, mercado, reloj e indicadores:
  - estrategia inexistente, `buy-hold`, parámetros y `orden` no válidos antes de leer la cartera;
  - cartera vacía → `CarteraNoImportada` sin llamar al mercado;
  - un único rango con todos los tickers y el calentamiento máximo, y el índice aparte con 5 sesiones;
  - un ticker en `sin_historico` → `TickersSinHistorico` con todos los afectados; `ProveedorNoDisponible` de la cartera se propaga; sin sesiones incluidas → `SinSesionesValoradas`;
  - el índice caído o sin datos → línea base no disponible con el motivo y el resto intacto;
  - sin estrategia seleccionada, todas con sus parámetros por defecto y sin la mejora de compras contra la señal; con ella, solo esa lleva sus parámetros y `seleccionada` verdadero.

## 5. Backend: API (HU-4)

- [x] 5.1 Crear `app/api/routers/backtests.py` con `POST /api/backtests`, el cuerpo opcional con `extra="forbid"`, la respuesta de la sección 4 y su registro en `main.py` (B7). Verificar que el OpenAPI generado documenta la ruta con `400`, `404`, `409`, `422`, `429` y `503`, que el cuerpo es opcional y que `uv run python -m app.scripts.exportar_openapi` la incluye.

## 6. Tests: integración por HTTP (HU-4)

- [x] 6.1 Test de integración de la ruta con la app real, PostgreSQL (Testcontainers), el reloj fijo y un proveedor de dobles (B8). Verificar un test por escenario:
  - `backtesting::Ejecución del backtest por HTTP::Backtest con estrategia seleccionada` (`rsi` con periodo 21; `cruce-medias`, `buy-hold` y `SPY` con sus resultados) y `::Backtest sin estrategia seleccionada` (sin cuerpo, sin mejora de compras contra la señal);
  - `::Petición no válida` (`404` y `400`), `::Línea base como estrategia seleccionada` (`buy-hold` → `404`), `::Sin cartera importada` (`409`), `::Proveedor de mercado no disponible` (`503` con `Retry-After`) e `::Índice de referencia sin datos` (`200` con la línea base no disponible y el motivo);
  - `backtesting::Datos de la cartera insuficientes para el backtest::Ticker sin histórico de precios` (`422`) y `::Compra posterior a la última sesión cerrada` (`409`);
  - `backtesting::Criterio de ordenación de la comparativa::Criterio no válido` (`400`) y `orden` `sharpe` en la respuesta con `orden_aplicado`;
  - `seguridad-api::Origen de las peticiones que envían datos::Cliente sin navegador` (sin `Origin` ni `Sec-Fetch-Site` → procesada) y `seguridad-api::Validación de parámetros con 400::Campo no admitido en el cuerpo` (`comision` → `400` con `ubicacion: cuerpo`);
  - la undécima petición del minuto → `429` con `Retry-After`;
  - la TWR de `cartera_real` coincide con la de `GET /api/cartera/rentabilidad/twr`.
- [x] 6.2 Quitar el bloque `[BE-05]` de `backend/tests/escenarios_pendientes.toml`. Verificar que `uv run python tests/trazabilidad.py --vitest <json> --playwright <json>` pasa, con "Sección de backtesting en pantalla" y "Métricas de riesgo en pantalla" aún pendientes de FE-04.

## 7. Documentación y contrato

- [x] 7.1 Actualizar el readme: sección 2.2 (motor de simulación, ejecución a la apertura siguiente, línea temporal de B2 y señal de las compras contra la señal), sección 3.2 (definiciones de B5 y B6), sección 4 con un ejemplo reducido de `POST /backtests` y los `409` y `422` del delta, sección 2.6 con los tests nuevos y sección 6 con el ticket. Verificar que el readme no contradice la spec `backtesting`.
- [x] 7.2 Regenerar los tipos del frontend (`npm run tipos`) y confirmar que `npm run typecheck` y `npx vitest run` pasan. Verificar con `git diff --exit-code -- src/shared/api` tras regenerar.

## Workflow follow-up

- Commit y push en `feature/entrega-2-sg` con el CI en verde; después `/opsx:archive be-05-backtest`, que sincroniza el requisito nuevo con la spec `backtesting`.
- Siguiente ticket: FE-03 (selector de estrategia compartido, señales y gráfico).
