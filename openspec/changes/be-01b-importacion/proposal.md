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

## Capabilities

### New Capabilities
_Ninguna._

### Modified Capabilities
_Ninguna._ Implementa requisitos que ya están en `importacion-cartera` y `seguridad-api`, así que el change declara `skip_specs: true`.

**Asignación de escenarios** (decidida con el usuario): los escenarios cuyo THEN es "la posición se importa con…" se prueban con `POST` y leyendo las posiciones guardadas en la BD de Testcontainers, que son las mismas que devolverá `GET /api/cartera/posiciones`. Dos escenarios pasan de BE-01b a BE-07, porque su THEN necesita lo que llega con ese ticket:
- `importacion-cartera::Sustitución de la cartera::Segunda importación`, que exige "una consulta posterior de posiciones";
- `importacion-cartera::Cantidades fraccionarias::Fracción de acción`, que exige "su rendimiento total es 50 USD".

BE-01b sí prueba la sustitución en la BD, con los tests de atomicidad y de concurrencia del ticket 2.

## Fuera de alcance

- **`GET /api/cartera/posiciones`**, el precio de referencia, el rendimiento y ST/LT (BE-07).
- **La pantalla de carga** y la comprobación en pantalla antes de enviar (FE-01).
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
- **API:** el OpenAPI de `POST /api/cartera/importacion` documenta el `201` y el `422` con un ejemplo, que es la DoD específica del ticket 2, y ya no el `501`.
- **readme:**
  - sección 4: el `422` en `problem+json`, sin el `501` temporal;
  - sección 6: criterios del ticket 2 con los dos escenarios movidos a BE-07;
  - sección 2.6: tests de contenido.
