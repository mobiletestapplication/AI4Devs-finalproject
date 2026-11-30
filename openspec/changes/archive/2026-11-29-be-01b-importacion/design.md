# Design

## Context

Ver proposal.md (Why). Estado de partida (OPS-01 a BE-01a):
- **Ruta:** `POST /api/cartera/importacion` lee el multipart en streaming (≤ 5 MiB) y llama a `importar_cartera(contenido, lector)`.
- **Lector:** `LectorXlsx.leer` valida el contenedor (`413` y `415`) y lanza `AnalisisNoDisponible`, el `501` temporal.
- **Esquema (DB-01):** `CARTERA_VIGENTE`, `IMPORTACION` y `POSICION` con sus CHECK. Hay modelos ORM, la fábrica de sesiones sin estado global y fixtures de Testcontainers con una transacción por test.
- **SEC-01:** errores en `problem+json` sin eco, límite de 5 importaciones por minuto antes del enrutado y log JSON sin secretos.
- **Fijado por el readme:**
  - sección 3: el formato del fichero, la conversión con `Decimal(repr(x))` y el redondeo `ROUND_HALF_UP`, y los pasos 0 a 4 de la sustitución con `pg_advisory_xact_lock`;
  - sección 4: los cuerpos del `201` (`posiciones_importadas`, `abiertas`, `cerradas`) y del `422` (`errores: [{fila, columna, mensaje}]`);
  - secciones 2.1 y 2.7: el puerto `Reloj` con la zona de Nueva York.

## Goals / Non-Goals

**Goals:**
- Que un fichero con cualquier error no modifique la cartera, y que la respuesta liste **todos** los errores con su fila, no solo el primero.
- Que el valor guardado sea exactamente el que se usa en los cálculos: `Decimal` con 6 decimales desde la celda hasta la BD, sin pasar por float.
- Que dos importaciones simultáneas dejen exactamente una importación vigente.

**Non-Goals:**
- Leer hojas distintas de la primera o detectar automáticamente la fila de cabeceras.
- Optimizar la inserción de más de 10.000 filas, que es el límite.

## Decisions

### I1. Tres piezas: adaptador lee, dominio valida, repositorio sustituye

```mermaid
flowchart LR
    R[POST /api/cartera/importacion] --> U[importar_cartera]
    U --> L[[LectorCartera]] -.-> LX["LectorXlsx<br/>contenedor + openpyxl<br/>celdas → FilaLeida"]
    U --> D["domain/importacion.py<br/>validar_filas(filas, hoy)"]
    U --> K[[Reloj]] -.-> RS[RelojNuevaYork]
    U --> P[[RepositorioCartera]] -.-> RP["RepositorioCarteraSql<br/>lock + insert + upsert + delete"]
    D -- errores --> E422[422 problem+json]
    RP --> OK[201 recuentos]
```

**El adaptador** (`LectorXlsx.leer(contenido) -> Lectura`):
- valida el contenedor (BE-01a), abre la primera hoja y asocia las cabeceras;
- convierte cada celda a un tipo de Python (`date`, `Decimal`, `str` o vacío) o a un error de formato de esa celda;
- aplica los límites de 10.000 filas y 10 s.

Devuelve `Lectura(filas: list[FilaLeida], errores: list[ErrorDeFila])`. Todo lo que depende de openpyxl o del formato de Excel queda en el adaptador.

**El dominio** (`validar_filas(lectura, hoy) -> list[NuevaPosicion]`) es puro:
- normaliza el ticker y aplica el patrón;
- comprueba que cantidad y precios sean positivos y estén dentro del rango de `NUMERIC(18, 6)`;
- rechaza cantidades con más de 6 decimales y redondea los precios;
- comprueba que la venta sea completa, no anterior a la compra y que no haya fechas futuras;
- comprueba que estén los campos obligatorios y que el fichero no esté vacío.

Suma sus errores a los del adaptador y lanza `FicheroNoValido(errores)` si hay alguno.

**El repositorio** (`RepositorioCartera.sustituir(sha256, posiciones) -> None`) hace la transacción de la sección 3.

**Beneficios:**
- Las reglas de negocio, que son las que tienen ejemplos numéricos en la spec, se prueban sin openpyxl ni BD, con un 95 % de cobertura del dominio.
- Un lector CSV futuro reutilizaría el dominio.

**Alternativa descartada:** validar en el adaptador. Mezclaría el formato de Excel con las reglas de la cartera y sacaría la lógica del dominio.

### I2. Cabeceras y filas
- **Cabeceras:** en la fila 1 de la primera hoja (`worksheets[0]`), comparadas tras `strip()` y `casefold()` con las de referencia (`Ticker`, `Fecha de compra`, `Cantidad`, `Precio de compra`, `Fecha de venta` y `Precio de venta`).
  - Falta alguna obligatoria: `422` con `fila: null`, `columna` la que falta y "Falta la columna obligatoria «X»". Se lista cada una y no se leen las filas.
  - Una cabecera de referencia repetida: `422` "La columna «X» está repetida", porque no se puede saber cuál usar.
  - Cualquier otra cabecera, por ejemplo `Comisión`, se ignora.
- **Filas:**
  - una fila con todas las columnas de referencia vacías (`None` o texto en blanco) se salta;
  - el número de fila es el de Excel (`fila >= 2`) y se guarda en `POSICION.fila`, así que los huecos se conservan.

### I3. Conversión de celdas en el adaptador

| Columna | Celda | Resultado |
|---|---|---|
| Fechas | `datetime` | `.date()`, descartando la hora (2024-12-20 15:30 → 2024-12-20) |
| Fechas | `date` | tal cual |
| Fechas | `str` que cumple `^\d{4}-\d{2}-\d{2}$` y es una fecha válida | `date.fromisoformat` |
| Fechas | Otra cosa | error "La fecha debe tener el formato AAAA-MM-DD" |
| Cantidad y precios | `int` | `Decimal(x)` |
| Cantidad y precios | `float` | `Decimal(repr(x))` (sección 3); `NaN` e `inf`, error |
| Cantidad y precios | `str` que cumple `^\s*-?\d+(\.\d+)?\s*$` | `Decimal(texto)` |
| Cantidad y precios | `str` con coma decimal | error "El decimal se escribe con punto, no con coma" |
| Cantidad y precios | Otra cosa | error "Debe ser un número" |
| Ticker | `str` | tal cual, normalizado en el dominio |
| Ticker | Número | `str(valor)` |
| Cualquiera | `bool` | error de formato |

- Con `data_only=True`, una fórmula sin valor calculado llega como `None`, así que el dominio la trata como un campo obligatorio vacío ("Falta la cantidad"), como pide el escenario.
- Un texto que empieza por `=` en el ticker es texto literal y no cumple el patrón.

### I4. Reglas de dominio y mensajes

Los mensajes son fijos y en castellano. Solo repiten el valor de una celda en el ticker no válido, recortado con `extracto(valor)` a 20 caracteres más `…`.

| Regla | `columna` | `mensaje` |
|---|---|---|
| Falta un campo obligatorio en una fila con datos | La que falta | "Falta el campo obligatorio «Cantidad»" (uno por campo) |
| Ticker no cumple `^[A-Z.\-]{1,10}$` tras `strip().upper()` | Ticker | "Ticker no válido: «=HYPERLINK("http://…»" |
| Cantidad ≤ 0 | Cantidad | "La cantidad debe ser mayor que 0" |
| Cantidad con más de 6 decimales | Cantidad | "La cantidad admite como máximo 6 decimales" |
| Precio de compra o de venta ≤ 0 | La del precio | "El precio de compra debe ser mayor que 0" |
| Valor ≥ 10¹² | La del valor | "El valor supera el máximo admitido" (rango de `NUMERIC(18, 6)`; evita un error de la BD) |
| Fecha de venta sin precio, o al revés | Fecha de venta o Precio de venta | "Venta incompleta: indica la fecha y el precio de venta" |
| Venta anterior a la compra | Fecha de venta | "La fecha de venta es anterior a la fecha de compra" |
| Fecha posterior a `hoy` | La de la fecha | "La fecha de compra 2026-12-01 es posterior a la fecha actual" |
| Ninguna fila con datos | — (`fila: null`) | "El fichero no contiene posiciones" |

- Los precios se redondean con `quantize(Decimal("0.000001"), ROUND_HALF_UP)`: 172,1234565 → 172,123457 y 172,5 → 172,500000. Este último es el mismo valor, sin cambiarlo.
- La cantidad no se redondea: se rechaza si tiene más de 6 decimales.
- Los errores se ordenan por fila y, dentro de cada fila, por el orden de las columnas de referencia.

### I5. Límites de 10.000 filas y 10 segundos
- **Filas:** el adaptador cuenta las filas con datos. Al llegar a la 10.001 deja de leer y devuelve un único error (`fila: null`): "El fichero supera el máximo de 10.000 filas de datos". Con 10.000 exactas se importan todas.
- **Tiempo:** en cada fila compara un cronómetro monotónico inyectado (`time.monotonic` por defecto) con el instante de inicio. Si pasan más de 10 s, deja de leer: "El fichero es demasiado complejo: su análisis supera 10 segundos".
- **Alternativa descartada:** un hilo con tiempo límite. No se puede interrumpir de forma segura y la sección 2.5 ya elige la comprobación cooperativa.
- **Sacrificio:** una sola celda que tardara más de 10 s no se cortaría. Con `read_only` y defusedxml, y las partes ya acotadas por BE-01a, una celda no puede costar tanto.

### I6. Sustitución atómica con bloqueo
`RepositorioCarteraSql.sustituir` sigue los pasos 0 a 4 de la sección 3 en `fabrica.begin()`:
1. `SELECT pg_advisory_xact_lock(:clave)`, con una constante del módulo;
2. `INSERT` de la `IMPORTACION` (UUID generado en la aplicación, D4 de DB-01) y de sus `POSICION`;
3. `INSERT … ON CONFLICT (id) DO UPDATE SET importacion_id = :nueva, actualizada_en = now()` en `CARTERA_VIGENTE`;
4. `DELETE FROM importacion WHERE id <> :nueva`, cuyas posiciones caen por `CASCADE`;
5. `COMMIT` al salir del bloque.

Los recuentos del `201` se calculan sobre la lista ya validada que se inserta, es decir, sobre las posiciones de la misma transacción.

**Alternativa descartada:** `SELECT … FOR UPDATE` sobre `CARTERA_VIGENTE`. No bloquea la primera importación, cuando la fila aún no existe (sección 3).

### I7. Reloj de Nueva York
- **Puerto:** `Reloj` en `application/puertos.py`, con `hoy() -> date`.
- **Adaptador:** `adapters/reloj.py` define `RelojNuevaYork`, con `datetime.now(ZoneInfo("America/New_York")).date()`.
- **Tests:** se sustituye por un `RelojFijo` mediante la dependencia de FastAPI. `FECHA_ACTUAL_FIJA` llega con el compose de tests de QA-01.

**Sacrificio:** a las 01:00 en Madrid del día 8, en Nueva York todavía es el día 7, así que una compra fechada el día 8 se rechaza como futura. Es coherente con las sesiones de mercado que usan BE-02 y BE-07.

### I8. Composición en FastAPI
- **Al arrancar,** `crear_app` crea el motor (`crear_motor(ajustes)`, que no conecta) y la fábrica de sesiones, y los guarda en `app.state`.
- **Dependencias** (`api/dependencias.py`): `obtener_lector`, `obtener_reloj` y `obtener_repositorio`, este último a partir de `request.app.state.fabrica`.
- **Tests:** los de integración sustituyen `obtener_repositorio` por uno ligado a la conexión transaccional del test, que se revierte, y `obtener_reloj` por uno fijo.
- **Atomicidad y concurrencia:** sus tests usan una base de datos propia del contenedor, porque necesitan `COMMIT` reales.

### I9. Resultado y registro
- **Resultado:** `importar_cartera` devuelve `ResultadoImportacion(posiciones, abiertas, cerradas)`, y la ruta responde `201` con `posiciones_importadas`, `abiertas` y `cerradas`.
- **Log:** una línea "importación aceptada" con `resultado: importada`, `sha256`, `tamano`, `posiciones`, `abiertas` y `cerradas`.
- **Rechazos `422`:** se registran con `resultado: fichero-no-valido`, el número de errores y su primer motivo sin valores de celda, es decir, el mensaje sin el extracto.
- **Nunca** se registra el nombre del fichero ni el valor de una celda.

### I10. Formulario de subida en el frontend: estructura y llamada a la API
La feature `features/cartera/` (sección 2.3) contiene:
- **`comprobarFichero.ts`**: función pura `comprobarFichero(fichero) -> string | null`. Devuelve el motivo si el nombre no termina en `.xlsx` (sin distinguir mayúsculas), "Solo se admiten ficheros .xlsx", o si pesa más de 5 MiB, "El fichero supera el tamaño máximo de 5 MB"; si no, `null`.
- **`api.ts`**: `importarCartera(fichero)` envía un `FormData` con el campo `fichero` a `POST /api/cartera/importacion` con `fetch`, en la misma ruta relativa que sirve nginx y que reenvía el proxy de Vite. Devuelve un resultado discriminado: `importada` con los recuentos, o `rechazada` con el problema leído.
- **`FormularioSubida.tsx`**: el componente, con su CSS.

En `shared/api/problema.ts`, `leerProblema(respuesta)` lee el `application/problem+json` (`title`, `detail`, `errores`, `reintentar_en`, `incidencia`) y tolera cuerpos que no lo son (red o proxy) con un mensaje genérico.

- **Tipos:** escritos a mano según la sección 4.
- **Alternativa descartada:** TanStack Query y los tipos generados con openapi-typescript. Son la elección de la sección 2.7, pero no aportan nada a una sola petición sin caché, y llegan con FE-01 junto a la Watchlist, que sí los necesita.
- **Sacrificio:** FE-01 sustituye los tipos manuales por los generados. La comprobación del CI de que están al día llega con ese ticket.

### I11. Control de selección accesible
- **Control:** `<input type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet">`, visualmente oculto pero accesible, asociado a un `<label>` con aspecto de botón, "Seleccionar fichero". Es enfocable con el teclado y se activa con Enter o Espacio.
- **`accept`:** filtra el explorador, pero no es una garantía, porque la persona puede elegir "todos los archivos". Por eso la comprobación de I10 se repite antes de enviar.
- **Botón "Importar":** está deshabilitado hasta que hay un fichero que supera la comprobación, y durante el envío muestra "Importando…" y queda deshabilitado.
- **Resultado:** se anuncia en una región `aria-live="polite"`, y los errores del `422` en una lista con fila, columna y motivo.

**Alternativa descartada:** un `<button>` que llama a `input.click()`. El `<label>` nativo funciona sin JavaScript extra y con los lectores de pantalla.

### I12. Mensajes del resultado, siempre como texto

| Respuesta | Lo que ve la persona |
|---|---|
| `201` | "Cartera importada: 3 posiciones (2 abiertas, 1 cerrada)" |
| `422` | "El fichero tiene N errores; no se ha importado ninguna posición" y la lista "Fila 4 · Cantidad: La cantidad debe ser mayor que 0" (sin fila ni columna si el error es del fichero) |
| `413` y `415` | El `detail` del servidor, por ejemplo "no se admiten ficheros con macros" |
| `429` | "Has hecho demasiadas importaciones seguidas. Vuelve a intentarlo en 42 s", con `reintentar_en` o, si falta, `Retry-After` |
| `403`, `5xx`, red u otro | "No se ha podido importar el fichero. Inténtalo de nuevo." más la incidencia si la hay |

Todo se pinta como texto de React (`{texto}`), nunca con `dangerouslySetInnerHTML` (fila 6 del mapa de amenazas). Un ticker con `<img src=x onerror=alert(1)>` se ve literal.

### I13. Diseño visual con impeccable dentro de la CSP
El diseño (jerarquía, estados vacío, seleccionado, enviando, éxito y error, foco y contraste) se trabaja con el skill impeccable durante el apply. Lo limita la CSP de nginx (`style-src 'self'`, `font-src 'self'`, `img-src 'self' data:`):
- solo hojas de estilo empaquetadas por Vite, nunca atributos `style` en línea ni `<style>` insertado en tiempo de ejecución;
- fuentes del sistema o servidas desde el propio origen, nunca de un CDN;
- iconos en SVG en línea en el JSX o como fichero local.

Si impeccable genera un `DESIGN.md`, se versiona en `frontend/` y el readme lo enlaza en la sección 1.3.

**Sacrificio:** el diseño es solo del formulario. La identidad visual completa del dashboard se fijará cuando lleguen la Watchlist y los paneles (FE-01 en adelante).

## Ajustes durante la implementación

- **El test de concurrencia no detectaba la ausencia del bloqueo (I6).** Con el orden insert → upsert → delete, el `ON CONFLICT` sobre la fila única de `CARTERA_VIGENTE` ya hace esperar a la segunda transacción hasta el `COMMIT` de la primera, así que dos importaciones simultáneas dejan una aunque no haya `pg_advisory_xact_lock`. Se comprobó quitando el bloqueo. El bloqueo se mantiene como defensa en profundidad (sección 3) y un test nuevo lo exige: mientras otra transacción lo tiene, la sustitución espera.

## Implicaciones de seguridad (subida de ficheros)

| Amenaza (sección 2.5) | Control en este change |
|---|---|
| 2. Zip bomb, en el contenido (A06 · A10) | ≤ 10.000 filas y ≤ 10 s, comprobados en cada fila, con lectura `read_only` en streaming |
| 4. XXE (A05 · A02) | openpyxl con defusedxml, ya comprobado al arrancar (BE-01a), sobre partes ya sin DTD |
| 5. Inyección de fórmulas (A05) | `data_only=True`: no se evalúa nada y una fórmula sin valor es un campo vacío; ticker con patrón estricto; precios > 0 |
| 6. XSS reflejado (A05) | Mensajes fijos, que solo repiten 20 caracteres de una celda (el ticker), siempre como texto JSON |
| 12. Fugas en los errores (A10) | `422` en `problem+json`. Cualquier error inesperado durante el análisis o la transacción hace rollback, deja la cartera intacta y acaba en el `500` genérico |
| 17. Registro (A09) | SHA-256, tamaño y recuentos, sin el nombre del fichero ni los valores de las celdas |

La BD repite las restricciones como segunda barrera (DB-01): si una validación de la aplicación fallara, un CHECK haría rollback de toda la importación.

## Risks / Trade-offs

- **[Riesgo] Insertar 10.000 filas por ORM es lento** → `add_all` con el `insertmanyvalues` de SQLAlchemy 2. El escenario "Límite exacto" mide el tiempo del test, que debe quedar por debajo de 5 s en local.
- **[Riesgo] openpyxl en `read_only` con `max_row` erróneo** en ficheros mal cerrados → no se usa `max_row`: se itera y se cuenta.
- **[Sacrificio] Los dos escenarios movidos a BE-07** quedan pendientes un ticket más. La sustitución ya está probada en la BD en este ticket.
- **[Riesgo] Escenarios de pantalla que dependen de la Watchlist:** "Extensión no admitida", "Fichero de más de 5 MB", "Rechazo del servidor tras la comprobación en pantalla" y "Carga con errores" terminan en "la Watchlist sigue mostrando la cartera anterior", y la Watchlist no existe todavía → su comportamiento se implementa y se prueba ahora sin citar el escenario, y FE-01 los cita cuando pueda comprobar también la Watchlist. Este change cierra "Selección con el explorador de archivos" y "Marcado en una celda", cuyo THEN no depende de ella.
- **[Riesgo] Una regla de estilos en línea rota por la CSP** → la comprobación manual en compose (tarea 5.4) abre la página servida por nginx y busca errores de CSP en la consola.

## Migration Plan

1. Sin cambios de esquema: el de DB-01 ya tiene todas las tablas. Se despliega con `docker compose up --build`.
2. **Rollback:** revertir el commit. Una importación hecha con esta versión deja datos válidos para el esquema actual.
