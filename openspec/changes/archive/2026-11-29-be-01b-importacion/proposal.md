# Proposal

## Why

Después de BE-01a, `POST /api/cartera/importacion` ya rechaza los contenedores peligrosos, pero cualquier `.xlsx` válido recibe un `501` temporal. Falta lo que da sentido al flujo principal (F1): leer la primera hoja, validar cada fila y sustituir la cartera vigente de forma atómica. Sin esto no hay cartera que consultar, y BE-07, FE-01 y todo lo que se calcula después están bloqueados.

Cubre el **ticket BE-01b** (ticket 2 de la sección 6 del readme) de la Entrega 2, feature **F1** e historia **HU-1**. Cierra los escenarios que la lista de pendientes asigna a BE-01b, salvo dos que pasan a BE-07 (ver Capabilities).

## What Changes

- **Lectura de la primera hoja con openpyxl** (`read_only=True`, `data_only=True`), tras la validación del contenedor de BE-01a:
  - cabeceras en la fila 1, sin importar el orden ni las mayúsculas;
  - las columnas adicionales se ignoran;
  - las filas totalmente vacías se saltan sin contarlas.
- **Conversión de celdas:**
  - fechas como fecha de Excel, tomando solo el día, o texto `AAAA-MM-DD`;
  - números, o texto con punto decimal, convertidos a `Decimal` sin pasar por float (`Decimal(repr(x))`);
  - cualquier otro formato es un error de la fila.
- **Validación por fila**, que acumula todos los errores del fichero:
  - ticker normalizado a mayúsculas con el patrón `^[A-Z.\-]{1,10}$`;
  - cantidad > 0 con ≤ 6 decimales;
  - precios > 0, redondeados a 6 decimales con `ROUND_HALF_UP`;
  - venta completa y no anterior a la compra;
  - fechas no futuras según el reloj de Nueva York;
  - campos obligatorios presentes.
- **Límites:** ≤ 10.000 filas de datos y ≤ 10 s de análisis, comprobado de forma cooperativa en cada fila.
- **`422 Unprocessable Entity`** en `problem+json` con la lista `errores: [{fila, columna, mensaje}]`. Los mensajes repiten como mucho 20 caracteres de una celda, seguidos de `…`.
- **Sustitución atómica** en una transacción:
  1. `pg_advisory_xact_lock`;
  2. `INSERT` de la importación y sus posiciones;
  3. *upsert* de `CARTERA_VIGENTE`;
  4. borrado de las demás importaciones.

  Responde **`201`** con `posiciones_importadas`, `abiertas` y `cerradas`.
- **Puertos nuevos:**
  - `RepositorioCartera`, implementado con SQLAlchemy;
  - `Reloj`, con la fecha de Nueva York y fijo en los tests.
- **Se elimina el `501` temporal de BE-01a.**
- **Log** de cada importación aceptada con el SHA-256, el tamaño y los recuentos. Nunca el nombre del fichero ni los valores de las celdas.
- **Fixtures:** el generador de BE-01a se amplía con los ficheros de contenido de la tabla de la sección 2.6 (10.000 y 10.001 filas, fórmulas, tickers…).

**Frontend: formulario mínimo de subida** (ampliación pedida por el usuario sobre la misma feature), en `features/cartera/`:
- un botón "Seleccionar fichero" que abre el explorador de archivos del equipo, limitado a `.xlsx`;
- el nombre del fichero elegido y un botón "Importar";
- antes de enviar, la comprobación en pantalla de la extensión `.xlsx` y del máximo de 5 MB (requisito "Comprobación del fichero en pantalla antes de enviarlo" de SEC-01);
- un indicador de progreso durante el envío;
- el resultado, siempre como texto: "Cartera importada: N posiciones (A abiertas, C cerradas)" para el `201`, la lista de errores con fila, columna y motivo para el `422`, el motivo del servidor para el `413` y el `415`, y los segundos de espera para el `429`;
- el diseño visual con el skill impeccable, dentro de la CSP estricta de nginx.

## Capabilities

### New Capabilities
_Ninguna._

### Modified Capabilities
- `importacion-cartera`: el requisito "Carga del fichero en pantalla" añade el escenario "Selección con el explorador de archivos" (botón "Seleccionar fichero" limitado a `.xlsx`, nombre del fichero elegido y botón "Importar"), con sus 4 escenarios existentes intactos. El resto de requisitos que implementa el backend ya estaban especificados.

**Asignación de escenarios** (decidida con el usuario): los escenarios cuyo THEN es "la posición se importa con…" se prueban con `POST` y leyendo las posiciones guardadas en la BD de Testcontainers, que son las mismas que devolverá `GET /api/cartera/posiciones`. Dos escenarios pasan de BE-01b a BE-07, porque su THEN necesita lo que llega con ese ticket:
- `importacion-cartera::Sustitución de la cartera::Segunda importación`, que exige "una consulta posterior de posiciones";
- `importacion-cartera::Cantidades fraccionarias::Fracción de acción`, que exige "su rendimiento total es 50 USD".

BE-01b sí prueba la sustitución en la BD, con los tests de atomicidad y de concurrencia del ticket 2.

## Fuera de alcance

- **`GET /api/cartera/posiciones`**, el precio de referencia, el rendimiento y ST/LT (BE-07).
- **De la pantalla de carga (FE-01):** arrastrar y soltar, la tabla Watchlist, la confirmación de sustitución cuando ya existe una cartera y el estado vacío según haya cartera o no, que necesitan `GET /api/cartera/posiciones` (BE-07). Los escenarios de la comprobación en pantalla terminan en "la Watchlist sigue mostrando la cartera anterior", así que su comportamiento se implementa ahora, pero se citan en FE-01.
- **TanStack Query y los tipos generados desde el OpenAPI** (FE-01). El formulario usa `fetch` y tipos escritos a mano.
- **`FECHA_ACTUAL_FIJA` y el compose de tests del E2E** (QA-01, parte 2). Aquí el reloj se fija en los tests inyectando el puerto.
- **El caso de uso de ejemplo `cartera-ejemplo.xlsx`** y que el seed lo use (BE-08).
- **Asignación FIFO, comisiones o divisas.** El alcance del MVP las excluye.

## Impact

- **Código nuevo:**
  - `backend/app/domain/importacion.py`, con la validación pura de las filas;
  - modelos de posición en `backend/app/domain/modelos.py`;
  - `FicheroNoValido` en `backend/app/domain/errores.py`;
  - `backend/app/adapters/reloj.py`;
  - `backend/app/infrastructure/db/repositorio_cartera.py`.
- **Código modificado:**
  - `lector_xlsx.py`, que ahora analiza la hoja;
  - `importar_cartera.py`, que valida, sustituye y devuelve el resultado;
  - `puertos.py`, `dependencias.py` y `routers/cartera.py`, que pasan al `201` y al `422`;
  - `api/errores.py`, que traduce el `422` y deja de traducir el `501`;
  - `main.py`, que crea el motor de la BD al arrancar, sin conectar todavía;
  - `registro.py`;
  - `tests/fixtures/generar.py`;
  - `tests/escenarios_pendientes.toml`.
- **Frontend nuevo:** `frontend/src/features/cartera/` (`api.ts`, `comprobarFichero.ts`, `FormularioSubida.tsx` y su CSS) y `frontend/src/shared/api/problema.ts`; el componente se monta en `src/app/App.tsx`.
- **API:** el OpenAPI de `POST /api/cartera/importacion` documenta el `201` y el `422` con un ejemplo, que es la DoD específica del ticket 2, y ya no el `501`.
- **readme:**
  - sección 1.3: el formulario de subida;
  - sección 2.3: los ficheros de `features/cartera/`;
  - sección 4: el `422` en `problem+json`, sin el `501` temporal;
  - sección 6: criterios del ticket 2 con los dos escenarios movidos a BE-07;
  - sección 2.6: tests de contenido.
