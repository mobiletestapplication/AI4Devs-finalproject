# Tasks

Ticket BE-04 (backlog de la sección 6, Entrega 2), feature F3 e historia HU-3. E1-E8 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario` y cumplen la Definition of Done común de la sección 6 del readme. Es solo backend: el selector, la tabla y el gráfico llegan con FE-03.

## 1. Backend: puerto de indicadores y adaptador TA-Lib (HU-3)

- [x] 1.1 Crear `app/domain/indicadores/puerto.py` con `IndicadoresTecnicos` (`rsi`, `sma`, `atr`, listas alineadas con `None` en el arranque) y `minimo_sesiones` (E1, E2). Verificar con tests unitarios sin TA-Lib:
  - `estrategias-indicador::Histórico mínimo de los indicadores::RSI con histórico insuficiente`: RSI(14) necesita 114 sesiones; `::Periodo personalizado`: RSI(21) necesita 121; `::Medias móviles sin margen adicional`: la SMA de 200 necesita 200;
  - el ATR(14) también necesita 114 y el mínimo de una SMA es su periodo.
- [x] 1.2 Añadir `TA-Lib>=0.6.5` a `pyproject.toml` y `uv.lock`, `talib` y `numpy` a los módulos prohibidos del dominio en import-linter y crear `app/adapters/indicadores/talib.py` (E1, E8). Verificar con tests de contrato:
  - RSI(14) frente a los valores publicados por StockCharts ChartSchool con tolerancia de 1e-6;
  - ATR(14): el oráculo con la semilla de StockCharts reproduce su hoja (1e-9), TA-Lib coincide con el oráculo con su propia semilla (1e-9) y las dos convenciones convergen con el histórico mínimo (E8);
  - los mismos indicadores frente a una implementación mínima de Wilder escrita solo en los tests, con series de 114 y 250 sesiones;
  - la SMA frente a la media aritmética, y el arranque devuelve `None` y no `NaN`;
  - `uv run lint-imports` pasa y falla si el dominio importa `talib` (comprobación manual y revertida).

## 2. Backend: dominio de estrategias (HU-3)

- [x] 2.1 Crear `app/domain/estrategias/catalogo.py` con `Parametro`, `Estrategia`, las dos estrategias, `obtener` y `validar_parametros`, y los errores `EstrategiaInexistente`, `TickerFueraDeCartera` y `ParametrosNoValidos` en `app/domain/errores.py` (E3). Verificar con tests unitarios:
  - `estrategias-indicador::Catálogo de estrategias::Consulta del catálogo`: `rsi` (14, 30, 70) y `cruce-medias` (50, 200) con descripción de reglas;
  - `estrategias-indicador::Validación de la petición de señales::Parámetros incoherentes` (media corta 200 y larga 50) y `::Parámetro fuera de rango` (sobreventa ≥ sobrecompra);
  - `estrategias-indicador::Parámetros admitidos de las estrategias::Parámetro de otra estrategia`, `::Periodo por debajo del mínimo` y `::Límite superior admitido`;
  - los motivos son fijos y no incluyen el valor recibido.
- [x] 2.2 Crear `rsi.py` y `cruce_medias.py` con las reglas y la intensidad (E4). Verificar con tests unitarios con los valores de la spec:
  - `estrategias-indicador::Reglas de la estrategia RSI::Sobreventa` (25 → Compra), `::Sobrecompra` (78 → Venta) y `::Zona neutral` (50 → Mantener), y RSI = 30 con sobreventa 30 → Mantener;
  - `estrategias-indicador::Reglas de la estrategia de cruce de medias::Media corta por encima` (105/100 → Compra) y `::Media corta por debajo` (95/100 → Venta); medias iguales → Mantener, también con una diferencia de 1e-12;
  - `estrategias-indicador::Intensidad de la señal::Intensidad RSI` (15 → 50), `::Intensidad de cruce de medias` (105/100 → 50) y `::Intensidad limitada` (130/100 → 100); la venta RSI y Mantener con intensidad 0.
- [x] 2.3 Crear `app/domain/estrategias/senales.py` con la evaluación de una serie (`PuntoSenal` por sesión con "Sin datos suficientes" antes del mínimo), la fecha desde la que se mantiene la señal y los cambios de señal (E2, E5). Verificar con tests unitarios con un indicador falso:
  - `estrategias-indicador::Fecha desde la que se mantiene la señal::Racha de la misma señal`: Mantener, Compra, Compra, Compra → la primera de las tres;
  - `estrategias-indicador::Fecha desde la que se mantiene la señal::Cambio en la última sesión`;
  - `estrategias-indicador::Fecha desde la que se mantiene la señal::Racha desde el primer cálculo`: no cuenta las sesiones sin histórico;
  - `estrategias-indicador::Histórico mínimo de los indicadores::RSI con el mínimo exacto`: con 114 sesiones se calcula y con 113 no;
  - los cambios de señal no incluyen la primera sesión evaluable.

  Verificar también una cobertura del 100 % de `app/domain/indicadores/` y `app/domain/estrategias/`.

## 3. Backend: casos de uso y errores HTTP (HU-3)

- [x] 3.1 Crear `app/application/consultar_senales.py` y `consultar_historico.py` con la ventana de datos de E5 y el orden de errores de E6. Verificar con tests unitarios con dobles de repositorio, mercado, reloj e indicadores:
  - estrategia inexistente y parámetros no válidos antes de leer la cartera;
  - cartera vacía → `CarteraNoImportada` sin llamar al mercado;
  - solo se piden los tickers con posición abierta, con `fecha_base = hoy − 365 días` y calentamiento igual al mínimo de la estrategia;
  - `estrategias-indicador::Señales actuales de la cartera::Ticker cerrado no incluido` y `::Histórico insuficiente` (150 sesiones para una media de 200), y un ticker sin ninguna barra → "Sin datos suficientes";
  - `ProveedorNoDisponible` se propaga;
  - el histórico recorta a `[desde, hasta]` con 365 días por defecto, y `TickerFueraDeCartera` si el ticker no está abierto.
- [x] 3.2 Añadir a `app/api/errores.py` la correspondencia `EstrategiaInexistente` y `TickerFueraDeCartera` → `404` y `ParametrosNoValidos` → `400` con el nombre del parámetro (E3, E6). Verificar con tests unitarios del manejador: `application/problem+json`, motivo fijo y el valor de la petición ausente en el cuerpo.

## 4. Backend: API (HU-3)

- [x] 4.1 Crear `app/api/routers/estrategias.py` con `GET /api/estrategias`, `GET /api/estrategias/{id}/senales` y `GET /api/estrategias/{id}/senales/{ticker}/historico`, el modelo de parámetros de consulta con `extra="forbid"`, la dependencia del puerto en `api/dependencias.py` y su registro en `main.py` (E7). Verificar que el OpenAPI generado documenta las tres rutas con las respuestas `400`, `404`, `409` y `503`, y que `uv run python -m app.scripts.exportar_openapi` las incluye.

## 5. Tests: integración por HTTP (HU-3)

- [x] 5.1 Test de integración de las rutas, con la app real, PostgreSQL (Testcontainers), el reloj fijo y un proveedor de dobles (E8). Verificar un test por escenario:
  - `estrategias-indicador::Catálogo de estrategias::Consulta del catálogo` y `estrategias-indicador::Parámetros admitidos de las estrategias::Catálogo con los rangos` (los rangos coinciden con los que se aplican);
  - `estrategias-indicador::Señales actuales de la cartera::Señales con parámetros por defecto` (AAPL y MSFT), `::Parámetros personalizados` (periodo 21 y sobreventa 25), `::Ticker cerrado no incluido` y `::Histórico insuficiente`;
  - `estrategias-indicador::Validación de la petición de señales::Estrategia inexistente` (`404`), `::Parámetros incoherentes` y `::Parámetro fuera de rango` (`400`), `::Sin cartera importada` (`409`) y `::Proveedor de mercado no disponible` (`503` con `Retry-After`);
  - `estrategias-indicador::Histórico de señales de un ticker::Histórico del último año` (una entrada por sesión, RSI, señal y lista de cambios) y `::Ticker fuera de la cartera` (`404`);
  - `estrategias-indicador::Parámetros admitidos de las estrategias::Parámetro de otra estrategia`, `::Periodo por debajo del mínimo` y `::Límite superior admitido`;
  - `seguridad-api::Host admitido::Host local`, `seguridad-api::Validación de parámetros con 400::Tipo de parámetro no válido` y `seguridad-api::Formato común de los errores::Valor de la petición no repetido` (`<script>alert(1)</script>` nombra `periodo` y no aparece en el cuerpo);
  - `seguridad-api::Datos del proveedor de mercado como entrada no confiable::Mensaje del proveedor con marcado`: el proveedor falla con `<script>alert(1)</script> limit exceeded` y la respuesta `503` no contiene ningún fragmento.
- [x] 5.2 Quitar el bloque `[BE-04]` de `backend/tests/escenarios_pendientes.toml`. Verificar que `uv run python tests/trazabilidad.py --vitest <json> --playwright <json>` pasa, con "Selección de estrategia en pantalla" y "Tabla y gráfico de señales en pantalla" aún pendientes de FE-03.

## 6. Documentación y contrato

- [x] 6.1 Actualizar el readme: sección 2.2 (el puerto, el adaptador TA-Lib y la ventana de datos), sección 3.2 (rangos de los parámetros y fecha desde la que se mantiene la señal), sección 4 con los tres endpoints y sus ejemplos, sección 2.6 con los tests de contrato y sección 6 con el ticket. Verificar que el readme no contradice la spec `estrategias-indicador`.
- [x] 6.2 Regenerar los tipos del frontend (`npm run tipos`) y confirmar que `npm run typecheck` y `npx vitest run` pasan. Verificar con `git diff --exit-code -- src/shared/api` tras regenerar.

## Workflow follow-up

- Commit y push en `feature/entrega-2-sg` con el CI en verde; después `/opsx:archive be-04-indicadores`, que sincroniza los dos requisitos nuevos con la spec `estrategias-indicador`.
- Siguiente ticket: BE-05 (backtest).
