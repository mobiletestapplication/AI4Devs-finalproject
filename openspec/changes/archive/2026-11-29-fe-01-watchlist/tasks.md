# Tasks

Ticket FE-01 (ticket 3 del backlog de la sección 6, Entrega 2), feature F1 y HU-1, con la parte 2 de QA-01 (E2E). W1-W9 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario` y cumplen la Definition of Done común de la sección 6 del readme.

## 1. Backend: reloj fijo y OpenAPI (HU-1)

- [x] 1.1 Añadir el ajuste opcional `FECHA_ACTUAL_FIJA`, `RelojFijo` en `app/adapters/reloj.py` y su elección en `obtener_reloj` (W7). Verificar con tests unitarios:
  - sin la variable → `RelojNuevaYork`;
  - con `2025-03-07` → `hoy()` es `2025-03-07` y `ahora()` es ese día a las 17:00 de Nueva York;
  - una fecha mal formada hace fallar el arranque con un error de configuración.
- [x] 1.2 Crear `app/scripts/exportar_openapi.py`, que escribe el OpenAPI en `frontend/src/shared/api/openapi.json` sin conectar a la BD (W5). Verificar con un test que el fichero generado contiene `/api/cartera/posiciones` y `PosicionRespuesta`.

## 2. Frontend: tipos y cliente de la API (HU-1)

- [x] 2.1 Añadir `openapi-typescript`, el script `npm run tipos` y los ficheros versionados `openapi.json` y `esquema.ts` en `shared/api/` (W5). Verificar que `npm run typecheck` pasa y que regenerar sin cambios en la API no produce diff.
- [x] 2.2 Crear `shared/api/cliente.ts` con `obtenerPosiciones` e `importarCartera` sobre los tipos generados, reutilizando `problema.ts`; `features/cartera/api.ts` deja de declarar tipos a mano (W5). Verificar con los tests existentes de `api.test.ts` adaptados y uno nuevo: `GET` con `200` devuelve las posiciones tipadas, y un error devuelve el `Problema`.
- [x] 2.3 Añadir `@tanstack/react-query`, el `QueryClientProvider` en `App.tsx` y `consultas.ts` con `usePosiciones` y `useImportar` (W4). Verificar con tests de Vitest:
  - un `201` invalida todo lo que cuelga de `['cartera']` y la consulta de posiciones se repite;
  - un `422` no invalida nada;
  - la mutación no se reintenta sola.

## 3. Frontend: carga y pantalla (HU-1)

- [x] 3.1 Convertir `FormularioSubida` en `ZonaCarga` con arrastrar y soltar (W1, W2), conservando sus tests actuales. Verificar con Vitest y `fireEvent.drop`:
  - `importacion-cartera::Carga del fichero en pantalla::Carga correcta`: al soltar un `.xlsx` válido se ve "Importando…", después el mensaje con el número de posiciones, y la tabla muestra las posiciones nuevas;
  - `importacion-cartera::Comprobación del fichero en pantalla antes de enviarlo::Extensión no admitida`: soltar `cartera.csv` muestra el motivo y no llama a la API;
  - `importacion-cartera::Comprobación del fichero en pantalla antes de enviarlo::Fichero de más de 5 MB`: soltar 6 MB muestra el motivo y no llama a la API;
  - `importacion-cartera::Comprobación del fichero en pantalla antes de enviarlo::Rechazo del servidor tras la comprobación en pantalla`: un fichero que pasa la comprobación y recibe `415` muestra el motivo del servidor;
  - soltar varios ficheros toma solo el primero.
- [x] 3.2 Crear `DialogoSustitucion` con `<dialog>` nativo (W3). Verificar con Vitest:
  - `importacion-cartera::Carga del fichero en pantalla::Confirmación de sustitución`: con cartera, "Importar" abre el aviso; "Cancelar" y `Escape` no llaman a la API; "Sustituir" la llama una vez;
  - sin cartera, "Importar" envía sin diálogo.
- [x] 3.3 Crear `PantallaCartera` con el estado vacío, la zona de carga y la tabla (W1, W9). Verificar con Vitest:
  - `importacion-cartera::Carga del fichero en pantalla::Pantalla sin cartera`: con lista vacía se ve "Carga tu fichero de posiciones para ver la Watchlist" y el control de carga, sin tabla;
  - `importacion-cartera::Carga del fichero en pantalla::Carga con errores`: con cartera, un `422` muestra la lista de errores con fila y motivo, y la tabla sigue con las posiciones anteriores.

## 4. Frontend: tabla Watchlist (HU-1)

- [x] 4.1 Añadir `@tanstack/react-table`, las funciones de formato (USD, %, signo `+`/`−`, cantidad) en `formato.ts` y `WatchlistTable` (W6). Verificar con tests unitarios del formato (`1234.5` → `$1,234.50`, `-100` → `−$100.00`, `20` → `+20.00 %`, `0` sin signo) y con Vitest de la tabla:
  - `importacion-cartera::Tabla Watchlist::Colores del rendimiento`: +200 USD en verde con `+` y −100 USD en rojo con `−`;
  - `importacion-cartera::Tabla Watchlist::Etiqueta de plusvalía`: `Short-Term` y `Long-Term` con clases distintas;
  - `importacion-cartera::Tabla Watchlist::Precio no disponible`: `—` en precio y rendimientos, y el motivo en el `title` y accesible por `aria-describedby`;
  - `importacion-cartera::Tabla Watchlist::Ordenar y filtrar`: filtro Abiertas + clic en rendimiento → solo abiertas ordenadas; segundo clic invierte; las filas sin precio quedan al final;
  - `aria-sort` cambia con la ordenación, y las flechas mueven el foco entre cabeceras;
  - un ticker con marcado se ve como texto.
- [x] 4.2 Estilos de la pantalla según `DESIGN.md` y actualización de la superficie de `.impeccable/` (W9). Verificar a mano en el navegador con la cartera de demo: contraste AA en verde y rojo, cifras alineadas a la derecha y la tabla usable a 375 px de ancho con desplazamiento horizontal dentro de su contenedor.

## 5. Tests: E2E con Playwright (QA-01 parte 2, HU-1)

- [x] 5.1 Crear `compose.e2e.yaml` con `PROVEEDOR_PRECIOS=ficheros` y `FECHA_ACTUAL_FIJA`, y `backend/tests/fixtures/e2e.py`, que genera los XLSX del E2E (W8). Verificar que `docker compose -f compose.yaml -f compose.e2e.yaml up -d --build` arranca sano y que `GET /api/cartera/posiciones` tras importar el XLSX válido devuelve precios de los CSV de demo.
- [x] 5.2 Añadir `@playwright/test`, `playwright.config.ts` (un worker, traza, vídeo y capturas al fallar, reporter JSON) y los tests de `frontend/e2e/` (W8):
  - paso 1, `importacion-cartera::Carga del fichero en pantalla::Pantalla sin cartera`;
  - paso 2, `importacion-cartera::Carga del fichero en pantalla::Carga correcta` (arrastrando el fichero);
  - paso 7, `importacion-cartera::Carga del fichero en pantalla::Carga con errores`;
  - paso 8, `importacion-cartera::Carga del fichero en pantalla::Confirmación de sustitución`;
  - `importacion-cartera::Mensajes de error sin eco del contenido::Marcado en una celda`: el texto se ve literal y no salta ningún `alert`;
  - carga y tabla solo con teclado (Tab, Enter, flechas en las cabeceras).

  Verificar que pasan tres veces seguidas en local.
- [x] 5.3 Ampliar `tests/trazabilidad.py` con `--playwright <json>` (lista de `npx playwright test --list --reporter=json`) y con su test unitario (W8). Verificar que un título de Playwright con un escenario inexistente hace fallar el script.
- [x] 5.4 Quitar el bloque `[FE-01]` de `backend/tests/escenarios_pendientes.toml`. Verificar que `uv run python tests/trazabilidad.py --vitest <json> --playwright <json>` pasa.

## 6. DevOps: CI (QA-01 parte 2)

- [x] 6.1 En el job `frontend`, exportar el OpenAPI con `uv`, regenerar los tipos y fallar con `git diff --exit-code` (W5). Verificar que un cambio de prueba en `PosicionRespuesta` sin regenerar hace fallar el paso (y revertirlo).
- [x] 6.2 Añadir el job `e2e` que depende de `backend-calidad`, `backend-tests` y `frontend`: compose de tests, Chromium de Playwright con caché, ejecución y subida de traza, vídeo y capturas si falla; y pasar la lista de Playwright al script de trazabilidad en `backend-calidad` (W8). Verificar con el CI en verde en el push de la rama.

## 7. Documentación

- [x] 7.1 Actualizar el readme: sección 1.3 con las capturas de la pantalla vacía, con cartera y con errores (DoD específica); sección 2.6 con el E2E, `--playwright` y `FECHA_ACTUAL_FIJA`; sección 6 con el ticket 3 y la fila FE-01 terminados. Verificar que el readme no contradice la spec `importacion-cartera`.

## Workflow follow-up

- Commit y push en `feature/entrega-2-sg` con el CI en verde; después `/opsx:archive fe-01-watchlist`.
- Siguiente ticket: BE-03 (TWR), que abre el bloque de backtesting.
