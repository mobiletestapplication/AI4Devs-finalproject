# Tasks

Ticket BE-01b (ticket 2 de la sección 6, Entrega 2), feature F1 y HU-1. I1-I9 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario`. Todas cumplen la Definition of Done común de la sección 6 del readme. La DoD específica es que el OpenAPI de `/api/cartera/importacion` documente el `422` con un ejemplo.

## 1. Backend: dominio (HU-1)

- [x] 1.1 Añadir a `app/domain/modelos.py` `FilaLeida`, `Lectura`, `NuevaPosicion` y `ErrorDeFila`, y a `app/domain/errores.py` `FicheroNoValido(errores)`. Crear `app/domain/importacion.py` con `validar_filas(lectura, hoy)` y `extracto(valor)` (I4). Verificar con tests unitarios con los valores de los escenarios, sin BD ni openpyxl:
  - `aapl` → `AAPL`;
  - `brk.b` → `BRK.B`;
  - cantidad 0 en la fila 4 y venta anterior en la fila 7 dan dos errores;
  - venta incompleta en los dos sentidos;
  - fechas de compra y de venta posteriores a `hoy`, con la fecha en el mensaje;
  - `=HYPERLINK("http://x","AAPL")` en la fila 3;
  - precio de compra 0 en la fila 5 y de venta −10 en la fila 6;
  - cantidad vacía en la fila 2;
  - ticker de 500 caracteres → 20 caracteres y `…`;
  - 0,1234567 → máximo de 6 decimales;
  - 2,5 acciones aceptadas;
  - 172,1234565 → 172,123457 y 172,5 sin cambios;
  - fila con solo el ticker → un error por campo que falta;
  - sin filas → "El fichero no contiene posiciones";
  - valor ≥ 10¹² → fuera de rango.

  Cobertura del 100 % del módulo.

## 2. Backend: lector XLSX (HU-1)

- [x] 2.1 Ampliar `tests/fixtures/generar.py` con `xlsx_con(cabeceras, filas)` para celdas de cualquier tipo (fechas de Excel con hora, números, textos, fórmulas sin valor calculado) y con `xlsx_de_n_filas(n)`. Verificar con tests del generador:
  - `xlsx_de_n_filas(10_001)` tiene 10.002 filas;
  - una fórmula se guarda sin valor calculado.
- [x] 2.2 Implementar en `LectorXlsx.leer` la lectura de la primera hoja, las cabeceras (I2), la conversión de celdas (I3) y los límites (I5) con un cronómetro inyectable, y eliminar `AnalisisNoDisponible` y el `501`. Verificar con tests de contrato sobre los fixtures:
  - cabeceras en minúsculas y en otro orden;
  - falta `Precio de compra` → error de columna;
  - cabecera repetida;
  - columna `Comisión` ignorada;
  - fila 3 vacía saltada, conservando los números de fila 2 y 4;
  - `2024-01-10` como texto;
  - `10/01/2024` → formato `AAAA-MM-DD`;
  - `172,50` → coma decimal;
  - fecha de Excel 2024-12-20 15:30 → 2024-12-20;
  - fórmula sin valor → vacía;
  - 10.001 filas → error de máximo;
  - un cronómetro falso que avanza 11 s → error de tiempo.

## 3. Backend: persistencia, reloj y caso de uso (HU-1)

- [x] 3.1 Añadir `RepositorioCartera` y `Reloj` a `app/application/puertos.py`, crear `app/adapters/reloj.py` (`RelojNuevaYork`, I7) y `app/infrastructure/db/repositorio_cartera.py` (`RepositorioCarteraSql`, I6). Verificar con tests de integración en una base de datos propia del contenedor:
  - dos importaciones seguidas dejan solo la segunda, con sus posiciones;
  - un error forzado a mitad de la inserción (`IntegrityError` por una fila duplicada) deja intacta la cartera anterior (atomicidad);
  - dos importaciones simultáneas en hilos dejan exactamente una importación y una cartera vigente que apunta a ella (concurrencia);
  - `RelojNuevaYork().hoy()` coincide con la fecha de `America/New_York`.
- [x] 3.2 Ampliar `importar_cartera(contenido, lector, reloj, repositorio) -> ResultadoImportacion` con la validación, el SHA-256, la sustitución y el registro de I9. Verificar con tests unitarios con dobles:
  - recuentos de abiertas y cerradas;
  - con errores, el repositorio no se llama;
  - una línea de log "importación aceptada" con `sha256` y sin valores de celdas;
  - una línea de rechazo `422` sin el extracto del ticker.

## 4. Backend: ruta (HU-1)

- [x] 4.1 Componer en `crear_app` el motor y la fábrica, y en `api/dependencias.py` `obtener_reloj` y `obtener_repositorio` (I8). Traducir `FicheroNoValido` a `422` en `problem+json` con `errores` en `api/errores.py`, y documentar en el OpenAPI de la ruta `201` y `422` con un ejemplo, ya sin el `501`. Verificar con:
  - un test del OpenAPI que comprueba los códigos y el ejemplo del `422`;
  - los tests de arranque en verde;
  - `lint-imports` en verde.
- [x] 4.2 Tests de integración de la ruta con el repositorio en la transacción del test y el reloj fijo el 2025-03-07, que leen la BD después de cada `POST`. Escenarios de **formato y contenido**:
  - `importacion-cartera::Formato del fichero de posiciones::*`;
  - `importacion-cartera::Tipos de celda admitidos::*`;
  - `importacion-cartera::Columnas adicionales y filas vacías::*`;
  - `importacion-cartera::Precisión de los precios::*`;
  - `importacion-cartera::Formato del ticker y de los precios::Ticker con punto`.

  Verificar con `uv run pytest tests/integration -k importacion`.
- [x] 4.3 Tests de integración de los **rechazos**, comprobando que la cartera sembrada no cambia:
  - `importacion-cartera::Rechazo de ficheros no válidos::{Falta una columna obligatoria, Filas con datos incoherentes, Venta incompleta, Fechas futuras}`;
  - `importacion-cartera::Formato del ticker y de los precios::{Ticker con fórmula, Precio no positivo, Fórmula sin valor calculado}`;
  - `importacion-cartera::Mensajes de error sin eco del contenido::Valor largo en un error`;
  - `importacion-cartera::Cantidades fraccionarias::Demasiados decimales`;
  - `importacion-cartera::Fichero sin filas de datos::*`;
  - `importacion-cartera::Límites de filas y de tiempo de análisis::*`. "Límite exacto" con 10.000 filas → `201` y 10.000 filas en la BD. "Análisis demasiado lento" con el lector sustituido por uno con un cronómetro falso.
- [x] 4.4 Tests de integración de **seguridad** con un fichero válido:
  - `seguridad-api::Origen de las peticiones que envían datos::Importación desde la propia aplicación` (`Origin: http://localhost:8080` → `201`);
  - `seguridad-api::Límite de frecuencia de las operaciones caras::Sexta importación en un minuto`: la sexta recibe `429` y la importación vigente es la misma que tras la quinta.
- [x] 4.5 Actualizar `backend/tests/escenarios_pendientes.toml`:
  - quitar los escenarios de BE-01b;
  - mover a `[BE-07]` "Sustitución de la cartera::Segunda importación" y "Cantidades fraccionarias::Fracción de acción".

  Verificar con el script de trazabilidad en verde y sin pendientes en `[BE-01b]`.

## 5. Calidad, CI y documentación (HU-1)

- [x] 5.1 Verificar la calidad completa en verde:
  - ruff, format, mypy e import-linter;
  - `pytest --cov=app --cov-fail-under=85` y cobertura de `app/domain` ≥ 95 %;
  - bandit;
  - pip-audit;
  - trazabilidad.
- [x] 5.2 Con `docker compose -f compose.yaml up -d --build`, comprobar a mano a través de nginx:
  - un XLSX válido de 3 posiciones da `201` con los recuentos;
  - en la BD hay exactamente esas 3 posiciones;
  - un XLSX con errores da `422` con la lista y no toca la cartera;
  - el log muestra "importación aceptada" con el SHA-256 y sin el nombre del fichero.
- [x] 5.3 Actualizar el readme:
  - **Sección 4:** `422` en `problem+json` con `errores`, sin el `501` temporal; la descripción del `201`.
  - **Sección 6:** criterios del ticket 2, con los dos escenarios movidos a BE-07.
  - **Sección 2.6:** tests de contenido e integración.

  Verificar que el readme no contradice las specs y con `openspec validate be-01b-importacion --strict`.
- [ ] 5.4 Hacer commit, subir la rama y comprobar que el CI queda en verde en GitHub. Verificar con `gh run view`.

## Workflow follow-up

- Archivar con `/opsx:archive`. Al no tener deltas, no modifica las specs vivas.
- Siguiente ticket: BE-02 (`be-02-datos-mercado`), que debe usar el validador de SEC-01 para los datos del proveedor.
