# Tasks

Ticket BE-03 (backlog de la sección 6, Entrega 2), feature F2 e historia HU-2. T1-T9 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario` y cumplen la Definition of Done común de la sección 6 del readme. Es solo backend: el panel llega con FE-02.

## 1. Backend: dominio de la rentabilidad (HU-2)

- [x] 1.1 Añadir los modelos (`Flujo`, `PeriodoTwr`, `PuntoCurva`, `ResultadoTwr`) a `app/domain/modelos.py` y crear `app/domain/rentabilidad.py` con la asignación de flujos a sesiones, la valoración diaria y la rentabilidad diaria con exclusión de sesiones sin inversión (T2-T5). Verificar con tests unitarios con `Decimal` exactos, sin BD ni red:
  - `rentabilidad-twr::Flujos de caja de la cartera::Compra y venta`: 10 acciones a 100 USD → aportación de 1.000 USD, y venta a 115 USD → retirada de 1.150 USD;
  - `rentabilidad-twr::Valoración diaria de la cartera::Posición abierta sin vender`: 10 acciones a 130 USD → 1.300 USD;
  - `rentabilidad-twr::Valoración diaria de la cartera::Cierre ausente en una sesión`: se usa el cierre anterior del ticker;
  - `rentabilidad-twr::Rentabilidad diaria::Sesión de compra`: 100 → 110 USD → 10 %;
  - `rentabilidad-twr::Rentabilidad diaria::Sesión sin flujos`: 1.100 → 990 USD → −10 %;
  - `rentabilidad-twr::Rentabilidad diaria::Sesión de venta`: 1.100 → 1.150 USD → 4,55 % y las sesiones siguientes sin posiciones quedan excluidas;
  - `rentabilidad-twr::Flujos en días sin sesión::Compra en sábado`: aportación del lunes y 5 %; `::Venta en domingo`: retirada del lunes, la posición no se valora ese lunes y 1,82 %; `::Festivo entre semana`: siguiente sesión con datos;
  - una compra posterior a la última sesión se ignora;
  - una compra y su venta en la misma sesión aportan y retiran, y no se valoran.
- [x] 1.2 Añadir en `rentabilidad.py` la TWR acumulada y anualizada y los periodos mensual y semanal (T5, T6). Verificar con tests unitarios:
  - `rentabilidad-twr::TWR acumulada::Encadenamiento de rentabilidades`: 10 % y −10 % → −1 %; `::Neutralidad frente a aportaciones`: 21 %;
  - `rentabilidad-twr::TWR anualizada::Periodo de dos años`: 21 % en 730 días → 10 %; `::Periodo inferior a un año`: 200 días → no aplicable con el motivo "periodo inferior a un año";
  - `rentabilidad-twr::TWR mensual y semanal::Mes completo`: `2025-03` con 3 % y sin marca de parcial; `::Semana parcial actual`: la última sesión es un miércoles → parcial; `::Mes sin inversión`: febrero sin TWR y marcado;
  - `2024-12-30` cae en `2025-W01`; el primer periodo es parcial si la primera sesión no es el primer día laborable, y un viernes cierra la semana.
- [x] 1.3 Añadir en `rentabilidad.py` la curva base 100 y el índice de referencia: rentabilidades del índice en las sesiones incluidas, su TWR, la diferencia y los periodos con el índice (T7). Verificar con tests unitarios:
  - `rentabilidad-twr::Curva de valor base 100::Curva de la cartera`: 10 % y −10 % → 110 y 99; `::Sesión excluida`: repite el valor, también en la curva del índice;
  - `rentabilidad-twr::TWR del índice de referencia::TWR del índice en las mismas sesiones`: 400 → 440 → 396 → 10 %, −10 % y −1 %;
  - `rentabilidad-twr::TWR del índice de referencia::Diferencia frente al índice`: 21 % y 10 % → 0,11;
  - `rentabilidad-twr::TWR del índice de referencia::Sesiones sin inversión excluidas también para el índice`: la subida de febrero no entra y febrero queda sin inversión en ambos;
  - `rentabilidad-twr::TWR del índice de referencia::Anualizada no aplicable para el índice`: 200 días;
  - el cierre del índice de un día sin cotización se rellena con el anterior.

  Verificar también una cobertura del 100 % de `app/domain/rentabilidad.py` y que 10.000 posiciones sobre 1.000 sesiones se calculan en menos de 2 segundos.

## 2. Backend: caso de uso y errores (HU-2)

- [x] 2.1 Añadir `CarteraNoImportada` y `SinSesionesValoradas` a `app/domain/errores.py` y su correspondencia a `409` en `app/api/errores.py` (T8). Verificar con tests unitarios del manejador: `409` con `application/problem+json`, motivo fijo y sin repetir datos de la petición.
- [x] 2.2 Crear `app/application/consultar_twr.py` (T1, T3, T7). Verificar con tests unitarios con dobles del repositorio, del mercado y del reloj:
  - cartera vacía → `CarteraNoImportada` sin llamar al mercado;
  - se piden todos los tickers (abiertos y cerrados) desde la primera compra con 0 sesiones, y el índice aparte con 5 sesiones de calentamiento;
  - un ticker en `sin_historico` → `TickersSinHistorico` con todos los afectados;
  - `ProveedorNoDisponible` de la cartera se propaga;
  - `ProveedorNoDisponible` o ausencia de histórico del índice → resultado sin índice y con el motivo "datos del índice de referencia no disponibles", y la TWR de la cartera intacta;
  - ninguna sesión incluida → `SinSesionesValoradas`.

## 3. Backend: API (HU-2)

- [x] 3.1 Añadir `GET /api/cartera/rentabilidad/twr` al router de cartera con los modelos de respuesta de la sección 4 (T8), el ticker del índice desde `Ajustes.benchmark_ticker` y la dependencia del caso de uso en `api/dependencias.py`. Verificar que el OpenAPI generado documenta la ruta con el ejemplo `0.210000` y las respuestas `409`, `422` y `503`, y que `uv run python -m app.scripts.exportar_openapi` la incluye.

## 4. Tests: integración por HTTP (HU-2)

- [x] 4.1 Test de integración de la ruta, con la app real, PostgreSQL (Testcontainers), el reloj fijo y un proveedor de ficheros con cuatro tickers (T9). Verificar un test por escenario:
  - `rentabilidad-twr::Consulta de la TWR por HTTP::Cartera importada`: `200` con todos los campos, TWR acumulada `0.21`, índice `SPY` `0.1` y diferencia `0.11`, y las series mensual y semanal;
  - `rentabilidad-twr::Consulta de la TWR por HTTP::Sin cartera importada`: `409`;
  - `rentabilidad-twr::Consulta de la TWR por HTTP::Ticker sin histórico de precios`: `422` con los tickers afectados;
  - `rentabilidad-twr::Consulta de la TWR por HTTP::Proveedor de mercado no disponible`: `503` con `Retry-After`;
  - `rentabilidad-twr::Consulta de la TWR por HTTP::Índice de referencia sin datos`: `200`, índice y diferencia vacíos y el motivo;
  - `rentabilidad-twr::Cartera sin sesiones valoradas::Compra posterior a la última sesión cerrada`: `409`;
  - `seguridad-api::Errores inesperados sin detalles internos::Excepción no controlada`: una excepción forzada en el cálculo → `500` con identificador de incidencia y sin traza;
  - los escenarios de cálculo de las tareas 1.1-1.3 con ejemplos numéricos se repiten por HTTP en al menos uno (compra en sábado y 21 % neutral), porque la spec pide dos niveles de prueba.
- [x] 4.2 Quitar el bloque `[BE-03]` de `backend/tests/escenarios_pendientes.toml`. Verificar que `uv run python tests/trazabilidad.py --vitest <json> --playwright <json>` pasa, con "Panel de rentabilidad en pantalla" aún pendiente de FE-02.

## 5. Documentación y contrato

- [x] 5.1 Actualizar el readme: sección 2.2 (el cálculo de la TWR es `Decimal` y no pandas, T2), sección 4 con un ejemplo de `GET /cartera/rentabilidad/twr` y el `409` por falta de sesiones, sección 2.6 con los tests nuevos y sección 6 con el ticket. Verificar que el readme no contradice la spec `rentabilidad-twr`.
- [x] 5.2 Regenerar los tipos del frontend (`npm run tipos`) y confirmar que `npm run typecheck` y `npx vitest run` pasan. Verificar con `git diff --exit-code -- src/shared/api` tras regenerar.

## Workflow follow-up

- Commit y push en `feature/entrega-2-sg` con el CI en verde; después `/opsx:archive be-03-twr`, que sincroniza el requisito nuevo con la spec `rentabilidad-twr`.
- Siguiente ticket: BE-04 (indicadores técnicos y estrategias).
