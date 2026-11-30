# Tasks

Ticket BE-07 (backlog de la sección 6, Entrega 2), feature F1 y HU-1. P1-P6 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario` y cumplen la Definition of Done común de la sección 6 del readme. Es solo backend: la tabla Watchlist llega con FE-01.

## 1. Backend: dominio de posiciones (HU-1)

- [x] 1.1 Añadir `PosicionValorada` a `app/domain/modelos.py` y crear `app/domain/posiciones.py` con `aniversario`, `plusvalia`, `dias_tenencia` y `valorar` (P3). Verificar con tests unitarios con los valores de los escenarios, sin BD ni red:
  - `importacion-cartera::Rendimiento total::Ganancia no realizada`: 10 acciones, 100 → 120 → 200 USD y 20 %;
  - `importacion-cartera::Rendimiento total::Pérdida realizada`: 5 acciones, 80 → 60 → −100 USD y −25 %;
  - `importacion-cartera::Clasificación de la plusvalía::Venta en el aniversario de la compra`, `::Venta al día siguiente del aniversario`, `::Compra un 29 de febrero` y `::Aniversario en año bisiesto`;
  - `importacion-cartera::Clasificación de la plusvalía::Posición abierta`: comprada hace 200 días → Short-Term; con `hoy` a más de un año → Long-Term;
  - 2,5 acciones, 100 → 120 → 50 USD;
  - sin precio de referencia → rendimiento vacío, con los días y la plusvalía calculados;
  - días de tenencia de una cerrada y de una abierta.

  Verificar también una cobertura del 100 % de `app/domain/posiciones.py`.

## 2. Backend: lectura de la cartera y caso de uso (HU-1)

- [x] 2.1 Añadir `posiciones_vigentes()` a `RepositorioCartera` y a `RepositorioCarteraSql` (P4), y `posiciones_vigentes` al doble del test de `importar_cartera`. Verificar con tests de integración en la transacción del test:
  - sin cartera → lista vacía;
  - tras dos importaciones, solo las posiciones de la vigente, ordenadas por fila y con `Decimal`.
- [x] 2.2 Crear `app/application/consultar_posiciones.py` (P1, P2). Verificar con tests unitarios con dobles del repositorio, del servicio de mercado y del reloj:
  - cartera vacía → `[]` sin llamar al servicio de mercado;
  - solo se piden los tickers abiertos, una vez cada uno, desde la primera compra abierta y con 0 sesiones;
  - una cerrada toma el precio y la fecha de venta sin precio de mercado;
  - una abierta toma el `cierre_sin_ajustar` de la última barra y su fecha;
  - un ticker en `sin_historico` va sin precio y con su motivo, y el resto con normalidad;
  - `ProveedorNoDisponible` → todas las abiertas sin precio y con el motivo de datos de mercado, las cerradas valoradas y sin excepción.

## 3. Backend: ruta (HU-1)

- [x] 3.1 Añadir `GET /api/cartera/posiciones` a `app/api/routers/cartera.py` con `list[PosicionRespuesta]`, el redondeo de P5 y un ejemplo en el OpenAPI. Verificar:
  - el OpenAPI (`/api/openapi.json`) contiene la ruta, su esquema y el ejemplo;
  - los importes se serializan como números con 2 decimales y los precios con sus 6 decimales, sin ceros a la derecha.
- [x] 3.2 Tests de integración de la ruta, con la app real, el repositorio en la transacción del test, el reloj fijo el 2025-03-07 a las 17:00 ET y el servicio de mercado con la caché de la transacción y un proveedor de dobles (P6). Verificar con un test por escenario:
  - `importacion-cartera::Consulta de posiciones::Cartera importada` y `::Sin cartera importada`;
  - `importacion-cartera::Precio de referencia::Posición abierta`, `::Posición cerrada`, `::Cotización no disponible` y `::Sin cotización intradía` (a las 15:00 ET con una barra del día en el proveedor);
  - `importacion-cartera::Rendimiento total::Ganancia no realizada` y `::Pérdida realizada`, y `importacion-cartera::Clasificación de la plusvalía::*` por HTTP con posiciones importadas;
  - `importacion-cartera::Sustitución de la cartera::Segunda importación`: 5 posiciones y después 2 → exactamente esas 2;
  - `importacion-cartera::Cantidades fraccionarias::Fracción de acción`: 2,5 acciones → cantidad 2,5 y 50 USD;
  - `seguridad-api::Datos del proveedor de mercado como entrada no confiable::Cierre no positivo`, `::Precio no numérico o no finito`, `::Máximo menor que el mínimo`, `::Fecha posterior a la fecha actual` y `::Datos de otro ticker`;
  - `seguridad-api::Límite de frecuencia de las operaciones caras::Consultas sin límite`: 100 peticiones en un minuto → ningún `429`;
  - con el proveedor caído y sin caché → `200` con las abiertas sin precio y con el motivo, nunca `503`.
- [x] 3.3 Quitar el bloque `[BE-07]` de `backend/tests/escenarios_pendientes.toml`. Verificar con `uv run python tests/trazabilidad.py --vitest <json de vitest list>` en verde.

## 4. Calidad, CI y documentación (HU-1)

- [x] 4.1 Actualizar el readme:
  - **Sección 4:** ejemplo de respuesta de `GET /cartera/posiciones` con los nombres de campo y el redondeo de P5;
  - **Sección 2.6:** tests de integración de la ruta con el proveedor de dobles;
  - **Sección 6:** la fila BE-07 del backlog, si cambia algo de su alcance.

  Verificar que el readme no contradice las specs y con `openspec validate be-07-posiciones --strict`.
- [x] 4.2 Verificar la calidad completa en verde:
  - ruff, format, mypy e import-linter;
  - `pytest --cov=app --cov-fail-under=85` y cobertura de `app/domain` ≥ 95 %;
  - bandit;
  - pip-audit;
  - trazabilidad.
- [x] 4.3 Con `docker compose -f compose.yaml up -d --build`, el seed cargado y `PROVEEDOR_PRECIOS=ficheros`, comprobar a mano a través de nginx que `GET /api/cartera/posiciones` devuelve 3 posiciones. `AAPL` y `NVDA` deben ir con precio de referencia y fecha, y `MSFT` con el precio de venta 435,00 y Short-Term. Después, dejar la pila como en `.env` y vaciar la caché de prueba.
  - _Hecho con la cartera de 12 posiciones que ya había en la BD local, en lugar del seed, para no sustituirla: `200` con las 12, `AAPL` al último cierre del CSV de demo, las cerradas al precio de venta y las abiertas sin CSV de demo sin precio y con su motivo._
- [ ] 4.4 Hacer commit, subir la rama y comprobar con `gh run view` que el CI queda en verde en GitHub.

## Workflow follow-up

- Archivar el change con `/opsx:archive be-07-posiciones` cuando el PR esté revisado, comprobando antes que el readme no contradice las specs.
- Siguiente ticket del flujo principal: FE-01 (carga y tabla Watchlist).
