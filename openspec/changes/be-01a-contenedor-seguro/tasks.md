# Tasks

Ticket BE-01a (Entrega 2), feature F1 y HU-1. C1-C10 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario`. Todas cumplen la Definition of Done común de la sección 6 del readme.

## 1. Backend: dependencias y arranque (HU-1)

- [x] 1.1 Añadir `python-multipart`, `openpyxl` y `defusedxml` a las dependencias de producción y regenerar `uv.lock`. Verificar con `uv sync --frozen` y con pip-audit sin vulnerabilidades.
- [x] 1.2 Comprobación al arrancar (C7): `crear_app` lanza `RuntimeError` si `openpyxl.xml.DEFUSEDXML` es falso. Verificar con un test que fuerza el valor a `False` con `monkeypatch` y espera el error, y con los tests de arranque en verde.

## 2. Tests: generador de fixtures (HU-1)

- [x] 2.1 Crear `backend/tests/fixtures/generar.py` (C9) con `xlsx_valido`, `csv`, `grande`, `ole`, `zip_bomb_declarada`, `proporcion_excesiva`, `demasiadas_entradas`, `con_macros`, `con_objeto_incrustado`, `con_vinculos_externos`, `con_doctype`, `con_parte_utf16`, `con_tipo_xlsm` y `cifrado`. Verificar con tests unitarios del propio generador:
  - `zip_bomb_declarada()` ocupa ≤ 256 KB y su índice declara ≥ 2 GiB;
  - `proporcion_excesiva()` ocupa entre 250 y 350 KB, declara entre 40 y 50 MiB y su proporción es > 100;
  - `grande()` mide 5 MiB + 1 byte;
  - `xlsx_valido()` se abre con openpyxl;
  - ningún fichero se escribe en disco.

## 3. Backend: validación del contenedor (HU-1)

- [x] 3.1 Crear `app/domain/errores.py` con `FicheroDemasiadoGrande`, `FicheroNoAdmitido` y `AnalisisNoDisponible` (C1), y traducirlos en `app/api/errores.py` a `413`, `415` y `501` en `problem+json` con el motivo como `detail`. Verificar con tests de los manejadores con una ruta de prueba que lanza cada error.
- [x] 3.2 Crear `app/adapters/xlsx/contenedor.py` con `validar_contenedor` (C3-C6). Verificar con tests de contrato (`tests/contract/`) sobre cada fixture, comprobando el error y el motivo exacto de las tablas de C3 y C4:
  - `xlsx_valido` pasa;
  - los errores inesperados de `zipfile` dan `FicheroNoAdmitido`;
  - validar `zip_bomb_declarada()` reserva menos de 100 MB según `tracemalloc`.
- [x] 3.3 Crear `app/application/puertos.py` (`LectorCartera`), `app/application/importar_cartera.py` con el registro de C10 y `app/adapters/xlsx/lector_xlsx.py`, que valida el contenedor y lanza `AnalisisNoDisponible` (C8). Verificar con:
  - un test unitario del caso de uso con un lector falso, que comprueba la línea de log con `resultado`, `motivo` y `tamano` y sin el nombre del fichero;
  - `uv run lint-imports` en verde.

## 4. Backend: ruta de importación (HU-1)

- [x] 4.1 Crear `app/api/subida.py` con `leer_fichero_multipart` (C2). Verificar con tests de integración:
  - un cuerpo con `Content-Length` > 5 MiB + 64 KiB da `413` sin leer el cuerpo;
  - un envío chunked de 6 MiB da `413`;
  - un cuerpo JSON da `400`;
  - un multipart sin campo `fichero` da `400`;
  - dos campos `fichero` dan `400`;
  - el `filename` `../../etc/passwd` se ignora.
- [x] 4.2 Crear `app/api/routers/cartera.py` con `POST /api/cartera/importacion` y `app/api/dependencias.py`, y montarlos en `crear_app`, con `413`, `415` y `501` documentados en el OpenAPI. Verificar con tests de integración contra la BD de Testcontainers, que siembran antes una cartera con el seed y comprueban que importación, posiciones y cartera vigente no cambian:
  - `importacion-cartera::Rechazo de ficheros no válidos::Fichero que no es XLSX`;
  - `importacion-cartera::Rechazo de ficheros no válidos::Fichero demasiado grande`;
  - `importacion-cartera::Rechazo de ficheros comprimidos peligrosos::Zip bomb`;
  - `importacion-cartera::Rechazo de ficheros comprimidos peligrosos::Proporción de compresión excesiva`;
  - `importacion-cartera::Rechazo de ficheros comprimidos peligrosos::Demasiadas entradas`;
  - `importacion-cartera::Rechazo de ficheros con contenido activo o no estándar::Libro con macros renombrado`;
  - `importacion-cartera::Rechazo de ficheros con contenido activo o no estándar::Formato OLE`;
  - `importacion-cartera::Rechazo de ficheros con contenido activo o no estándar::Entidad XML externa`, cuya respuesta no contiene `root:` ni `passwd`;
  - `importacion-cartera::Rechazo de ficheros con contenido activo o no estándar::Vínculos externos`;
  - además, `xlsx_valido()` da `501` y la cartera no cambia, y el test de SEC-01 "Importación desde otra web" sigue dando `403` con la ruta ya creada.
- [x] 4.3 Quitar los 9 escenarios de BE-01a de `backend/tests/escenarios_pendientes.toml`. Verificar con el script de trazabilidad en verde y con 15 escenarios con test (los 6 de SEC-01 y estos 9).

## 5. Calidad, CI y documentación (HU-1)

- [x] 5.1 Verificar la calidad completa en verde:
  - ruff, format, mypy e import-linter;
  - `pytest --cov=app --cov-fail-under=85` y cobertura de `app/domain` ≥ 95 %;
  - bandit;
  - pip-audit;
  - el script de trazabilidad.
- [x] 5.2 Con `docker compose -f compose.yaml up -d --build`, comprobar a mano a través de nginx en `http://localhost:8080`:
  - `curl -F fichero=@<csv>` da `415`;
  - un fichero de 5,5 MB da `413` en `problem+json`, de la API y no de nginx;
  - `xlsx_valido()` da `501`;
  - el healthcheck de `api` sigue `healthy`.
- [x] 5.3 Actualizar el readme:
  - **Sección 2.5:** detalles de implementación del orden de validación (UTF-8, entradas cifradas, MiB) si difieren.
  - **Sección 2.6:** fixtures generados y la prueba de memoria de la zip bomb.
  - **Sección 4:** el `501` temporal de `POST /cartera/importacion` hasta BE-01b.

  Verificar que el readme no contradice las specs y con `openspec validate be-01a-contenedor-seguro --strict`.
- [ ] 5.4 Hacer commit, subir la rama y comprobar que el CI queda en verde en GitHub. Verificar con `gh run view`.

## Workflow follow-up

- Archivar con `/opsx:archive`. Al no tener deltas, no modifica las specs vivas.
- Siguiente ticket: BE-01b (`be-01b-importacion`). Sustituye el `501` por el análisis del contenido y el `201`, y reutiliza el generador de fixtures.
