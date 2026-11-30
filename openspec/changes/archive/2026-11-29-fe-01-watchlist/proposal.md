# Proposal: fe-01-watchlist

## Why

Tras BE-01b y BE-07, la cartera se puede importar y consultar con precio de referencia, rendimiento y plusvalía, pero solo con Swagger o curl. En pantalla solo existe el formulario mínimo de subida de be-01b: no hay Watchlist, no se puede arrastrar el fichero y una importación sustituye la cartera sin avisar. FE-01 cierra el flujo principal de la Entrega 2 (subir XLSX → validar y persistir → ver la Watchlist con ST/LT), que es el punto de corte seguro de la entrega.

Cubre el **ticket FE-01** (ticket 3 del backlog de la sección 6 del readme), feature **F1** e historia **HU-1**. Incluye la **parte 2 de QA-01** (job `e2e` con Playwright), como indica la sección 2.6 del readme.

## What Changes

- **Carga del fichero** en `features/cartera/`: el formulario de be-01b pasa a ser una zona de carga que también acepta arrastrar y soltar, con la misma comprobación en pantalla (`.xlsx`, 5 MB), el indicador de progreso, el mensaje de éxito con el número de posiciones y los mensajes de `422`, `413`, `415` y `429` que ya existen.
- **Estado vacío:** sin cartera, la pantalla invita a cargar el fichero de posiciones.
- **Confirmación de sustitución:** si ya hay cartera, un diálogo avisa de que será sustituida y solo se importa si la persona confirma.
- **Tabla Watchlist** con TanStack Table sobre `GET /api/cartera/posiciones`: columnas ticker, estado, cantidad, precio de compra, precio de referencia, rendimiento en USD y en %, y plusvalía; ordenación por cualquier columna (se invierte al volver a pulsar), filtro abiertas / cerradas / todas, formato USD y %, rendimiento en verde con `+` y en rojo con `−`, etiqueta `Short-Term` / `Long-Term`, y `—` con el motivo en un tooltip cuando no hay precio.
- **TanStack Query** para la consulta de posiciones y la importación; tras importar se invalidan las consultas que dependen de la cartera (posiciones y, cuando existan, rentabilidad, señales y recomendaciones).
- **Tipos generados desde el OpenAPI** con openapi-typescript en `shared/api/`, que sustituyen a los escritos a mano en be-01b; el job `frontend` del CI comprueba que están al día.
- **E2E con Playwright** (QA-01, parte 2): `compose` de tests con `PROVEEDOR_PRECIOS=ficheros` y `FECHA_ACTUAL_FIJA`, los pasos 1, 2, 7 y 8 del recorrido de la sección 2.6, "Marcado en una celda" y el manejo solo con teclado; nuevo job `e2e` en el CI, y el script de trazabilidad lee también el informe de Playwright.
- **Backend:** solo la variable `FECHA_ACTUAL_FIJA`, que fija el reloj y que únicamente define el compose de tests.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

Ninguna. El change implementa requisitos que ya están en la spec viva `importacion-cartera` ("Carga del fichero en pantalla", "Tabla Watchlist" y "Comprobación del fichero en pantalla antes de enviarlo"), así que lleva `skip_specs: true`. Al aplicarlo se quita el bloque `[FE-01]` de `backend/tests/escenarios_pendientes.toml`.

## Fuera de alcance

- **Cabecera de resumen y descarga del ejemplo** (FE-06, Entrega 3), que dependen de BE-08.
- **Las pestañas Rentabilidad, Estrategias, Backtesting y Recomendaciones:** siguen como texto en la navegación. La invalidación de sus consultas queda preparada por la clave común, sin consultas reales todavía.
- **Los pasos 3 a 6 del recorrido E2E** (rentabilidad, estrategias, backtest y recomendaciones), que se añaden con sus tickets.
- **Paginación o virtualización de la tabla:** la cartera de un usuario cabe en una tabla simple (el límite es 10.000 filas y el caso real son decenas).
- **Cambios en la API:** `GET /api/cartera/posiciones` y `POST /api/cartera/importacion` se consumen tal como están.
- **El job `release` y las imágenes publicadas** (REL-01).

## Impact

- **Frontend:** `features/cartera/` (zona de carga, diálogo, Watchlist, consultas), `shared/api/` (tipos generados, cliente), `app/App.tsx` (proveedor de TanStack Query). Dependencias nuevas: `@tanstack/react-query`, `@tanstack/react-table`; de desarrollo, `openapi-typescript` y `@playwright/test`.
- **Backend:** `FECHA_ACTUAL_FIJA` en los ajustes y un reloj fijo en `adapters/`, elegido en `api/dependencias.py`; un script que exporta el OpenAPI a fichero.
- **Tests:** Vitest de los componentes nuevos; Playwright en `frontend/e2e/`; `tests/trazabilidad.py` acepta `--playwright <json>`.
- **DevOps:** `compose.e2e.yaml`, job `e2e` en `.github/workflows/ci.yml` (con traza, vídeo y capturas como artefactos si falla) y la comprobación de tipos en el job `frontend`.
- **Documentación:** readme, secciones 1.3 (capturas de la pantalla vacía, con cartera y con errores), 2.6 (E2E y trazabilidad), 4 y 6 (ticket 3 y backlog).
