# Design

## Context

Ver proposal.md (Why). Estado de partida (OPS-01 a SEC-01):
- **Seguridad de la API:** los middlewares de SEC-01 ya rechazan `Host` ajeno (`400`), origen ajeno (`403`) y la sexta importación por minuto (`429`) antes del enrutado, sin leer el cuerpo.
- **Errores:** todos salen en `application/problem+json` sin repetir valores de la petición (`app/api/errores.py`).
- **BD y registro:** el esquema de la sección 3 existe (DB-01) y hay log JSON con filtro de secretos (`app/infrastructure/registro.py`).
- **Aún no hay** ni rutas de negocio, ni `application/puertos.py`, ni adaptador XLSX, ni `domain/errores.py`.
- **Dependencias:** no están instaladas `python-multipart` ni `openpyxl`. `defusedxml` solo está como dependencia transitiva.
- **nginx:** admite cuerpos de hasta 6 MB (`client_max_body_size 6m`), para que el `413` en JSON lo genere la API.
- **Fijado de antemano:** la sección 2.5 del readme ya decide el orden de validación, los umbrales y sus motivos, y la sección 2.6 la tabla de fixtures maliciosos.

## Goals / Non-Goals

**Goals:**
- Que ningún fichero llegue a openpyxl sin haber superado las comprobaciones del contenedor, y que cada comprobación sea más barata que la siguiente.
- Que la memoria y el tiempo usados para rechazar un fichero malicioso estén acotados por el tamaño de la subida (≤ 5 MB) y por lo que declara el índice ZIP, nunca por lo que descomprimiría.
- Fixtures maliciosos reproducibles, generados en el test, sin binarios en el repositorio.

**Non-Goals:**
- Analizar el contenido de la hoja (BE-01b).
- Detectar malware o contenido malicioso en celdas: no se ejecuta nada y las fórmulas se leen sin evaluar (BE-01b, `data_only=True`).

## Decisions

### C1. Arquitectura de la importación: ruta → caso de uso → puerto → adaptador

```mermaid
flowchart LR
    R["POST /api/cartera/importacion<br/>api/routers/cartera.py"] --> S["leer_fichero_multipart<br/>api/subida.py<br/>≤ 5 MB en streaming"]
    S --> U["importar_cartera<br/>application"]
    U --> P[["LectorCartera<br/>application/puertos.py"]]
    P -.implementa.-> L["LectorXlsx<br/>adapters/xlsx/lector_xlsx.py"]
    L --> C["validar_contenedor<br/>adapters/xlsx/contenedor.py"]
    C -- FicheroDemasiadoGrande --> E413[413]
    C -- FicheroNoAdmitido --> E415[415]
    L -- AnalisisNoDisponible<br/>(hasta BE-01b) --> E501[501]
```

- **Errores de dominio** (`domain/errores.py`): `FicheroDemasiadoGrande(motivo)`, `FicheroNoAdmitido(motivo)` y el temporal `AnalisisNoDisponible`. `api/errores.py` los traduce a `413`, `415` y `501` en el manejador único que anticipa la sección 4.
- **El caso de uso** recibe los bytes y el puerto. En BE-01a solo delega en `LectorCartera.leer`, y BE-01b le añade la sustitución.
- **La ruta** construye el adaptador en `api/dependencias.py`, la raíz de composición de la sección 2.3.

**Beneficio:** BE-01b solo cambia el final de `LectorXlsx.leer`, de lanzar el `501` a analizar la hoja, y el caso de uso. La ruta, la lectura del cuerpo y la validación no se tocan.

**Alternativa descartada:** validar en la ruta. Mezclaría HTTP con el formato del fichero y obligaría a BE-01b a reorganizar el código.

### C2. Lectura del multipart en streaming con python-multipart
`api/subida.py` lee `request.stream()` y lo pasa por `python_multipart.MultipartParser`:
- **Rechazo antes de leer:** si `Content-Length` supera 5 MB más 64 KB de cabeceras multipart.
- **Corte en streaming:** el `413` salta en cuanto los datos del campo `fichero` superan 5 MB, sin leer el resto.
- **Otros casos:**
  - si el cuerpo no es `multipart/form-data` o falta el campo `fichero`, responde `400` (formato común de errores), porque es un parámetro no válido;
  - se ignoran el `filename` y el `Content-Type` de la parte;
  - si llega más de un campo `fichero`, responde `400`.
- **Unidades:** 5 MB son 5 MiB (5.242.880 bytes) y 50 MB, 50 MiB, coherente con el `6m` de nginx. Los fixtures usan 5 MiB + 1 byte.

**Beneficios:**
- La memoria queda acotada a 5 MB más el búfer.
- No hay ficheros temporales en disco.
- El `413` llega sin recibir el resto del cuerpo, aunque el cliente no envíe `Content-Length` (chunked).

**Alternativa descartada:** `UploadFile` o `request.form()` de Starlette. FastAPI lee y guarda todo el multipart antes de llamar a la ruta, así que el corte llegaría tarde.

**Sacrificio:** hay más código propio que con `UploadFile`. Se prueba con un cuerpo de 6 MB, con un envío chunked y con la ausencia de campo.

### C3. Firma e índice ZIP sin descomprimir
`validar_contenedor(datos)` aplica, en este orden:

| Paso | Comprobación | Respuesta y motivo |
|---|---|---|
| 1 | Los 4 primeros bytes son `D0 CF 11 E0` (OLE) | `415` "el fichero no es un XLSX estándar" |
| 2 | No empieza por `PK\x03\x04` o `zipfile` no puede leer el directorio central (`BadZipFile`) | `415` "el fichero no es un XLSX estándar" |
| 3 | Más de 1.000 entradas | `413` "el fichero supera el máximo de 1.000 entradas" |
| 4 | Suma de `file_size` > 50 MiB | `413` "el contenido descomprimido supera el límite de 50 MB" |
| 5 | Suma de `file_size` / suma de `compress_size` > 100 | `413` "la proporción de compresión supera 100:1" |
| 6 | Alguna entrada cifrada (bit 0 de `flag_bits`) | `415` "el fichero no es un XLSX estándar" |

`zipfile.ZipFile` solo lee el directorio central: abrirlo no descomprime nada.

**Alternativa descartada:** comprobar el tamaño descomprimiendo en un búfer acotado. Funciona, pero gasta CPU en lo que el índice ya declara. La descompresión acotada se reserva para el paso C5, que solo lee partes XML de un contenedor ya dentro de los límites.

### C4. Partes prohibidas por nombre
Sobre los nombres del índice, sin distinguir mayúsculas:

| Partes | Motivo del `415` |
|---|---|
| Cualquier nombre que contenga `vbaproject` | "no se admiten ficheros con macros" |
| Las que empiezan por `xl/embeddings/` o `xl/activex/` | "no se admiten objetos incrustados" |
| Las que empiezan por `xl/externallinks/` | "no se admiten vínculos externos" |

Va antes de C5 porque no descomprime nada. Un `.xlsm` renombrado da el motivo de macros, que es el más útil, antes que el de tipo de contenido.

### C5. Partes XML sin DTD ni entidades, y en UTF-8
Cada entrada `.xml`, `.rels` o `.vml` se lee en bloques de 64 KB con `ZipFile.open`, que corta en el `file_size` declarado. Se rechaza con `415`:
- si alguna empieza por un BOM UTF-16 o UTF-32, o declara un `encoding` distinto de UTF-8 en su declaración XML: "el fichero no es un XLSX estándar";
- si contiene `<!DOCTYPE` o `<!ENTITY`, sin distinguir mayúsculas y conservando los últimos 16 bytes entre bloques: "no se admiten declaraciones DTD ni entidades XML".

En total se leen como mucho 50 MiB, el límite del paso C3.

**Por qué el UTF-8:** una parte en UTF-16 escondería `<!DOCTYPE` de una búsqueda por bytes. Excel siempre escribe en UTF-8.

**Defensa en profundidad:** BE-01b analiza con openpyxl, que usa defusedxml (C7).

**Alternativa descartada:** confiar solo en defusedxml. Rechazaría la entidad con una excepción del analizador, sin un motivo claro y después de empezar a analizar.

### C6. Tipo de contenido principal
Se analiza `[Content_Types].xml` con `defusedxml.ElementTree`, con la DTD ya descartada en C5. Debe declarar `/xl/workbook.xml` con `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml`. Se rechazan con `415` "el fichero no es un XLSX estándar":
- `macroEnabled.main+xml` (`.xlsm`);
- `template.main+xml` (`.xltx`);
- `.xlsb`;
- un `[Content_Types].xml` ausente o mal formado.

### C7. openpyxl con defusedxml, comprobado al arrancar
- **Dependencias de producción:** `openpyxl` y `defusedxml`.
- **Al arrancar:** `crear_app` comprueba `openpyxl.xml.DEFUSEDXML` y lanza `RuntimeError("openpyxl no usa defusedxml")` si es falso (sección 2.5: "La API no arranca si openpyxl no usa defusedxml").
- **Generador de fixtures:** también usa openpyxl para escribir el libro base.

**Sacrificio:** openpyxl entra en este ticket aunque el análisis sea de BE-01b. Es la forma de poder comprobar ya la condición de arranque.

### C8. Respuesta temporal 501
Cuando el fichero supera C3 a C6, `LectorXlsx.leer` lanza `AnalisisNoDisponible`, que se traduce a `501` en `problem+json` con el título "Importación no disponible" y el detalle "El análisis del contenido llega con BE-01b". La cartera no se toca.
- La ruta se publica en el OpenAPI con `413`, `415` y `501`.
- BE-01b elimina `AnalisisNoDisponible` y documenta `201` y `422`.

**Alternativas descartadas** (elegidas por el usuario):
- no crear la ruta hasta BE-01b, lo que dejaría BE-01a sin escenarios cerrados;
- ocultarla del OpenAPI.

### C9. Generador de fixtures en memoria
`backend/tests/fixtures/generar.py` expone funciones que devuelven `bytes`:
- **Base:** `xlsx_valido(filas)`, escrito con openpyxl.
- **Variantes maliciosas**, que reabren ese ZIP con `zipfile` y lo modifican:
  - `con_macros`: añade `xl/vbaProject.bin`;
  - `con_vinculos_externos`: añade `xl/externalLinks/externalLink1.xml`;
  - `con_objeto_incrustado`;
  - `con_doctype`: añade `<!DOCTYPE` con una entidad `file:///etc/passwd` en `xl/worksheets/sheet1.xml`;
  - `con_parte_utf16`;
  - `con_tipo_xlsm`;
  - `cifrado`;
  - `demasiadas_entradas(1500)`.
- **`zip_bomb_declarada()`**: unos 200 KB reales. El directorio central se reescribe con `struct` para que declare 2 GiB descomprimidos, igual que una bomba real vista desde el índice.
- **`proporcion_excesiva()`**: unos 300 KB comprimidos y unos 40 MB descomprimidos, con 40 MB de ceros desinflados y 260 KB aleatorios almacenados, en una proporción de unos 134:1.
- **Sin ZIP:** `ole()`, que empieza por `D0 CF 11 E0`; `csv()`; y `grande()`, de 5 MiB + 1 byte.

Los tests de la tabla de la sección 2.6 que dependen del contenido (10.001 filas, fórmulas, tickers) se añaden en BE-01b con este mismo generador.

**Alternativa descartada:** versionar los ficheros, que la sección 2.6 descarta porque los antivirus del CI los marcarían.

### C10. Registro de las importaciones rechazadas
`importar_cartera` registra en `app.importacion` una línea por fichero rechazado, con:
- `resultado` (`fichero-demasiado-grande`, `fichero-no-admitido` o `analisis-no-disponible`; el código HTTP no se registra aquí porque la capa de aplicación no conoce HTTP);
- `motivo` (el texto fijo);
- `tamano` (bytes recibidos).

Nunca registra el nombre del fichero ni su contenido. BE-01b añade el SHA-256 y el resultado de las importaciones aceptadas (fila 17 del mapa de amenazas).

## Ajustes durante la implementación

- **El log de C10 registra `resultado` (el tipo de rechazo) en lugar del código HTTP,** para no llevar HTTP a la capa de aplicación.
- **El rechazo por tamaño también se registra.** Ocurre al leer el cuerpo (C2), antes del caso de uso, así que la ruta lo registra con `registrar_rechazo` y el `Content-Length` declarado. Se detectó al revisar el log en compose: el `413` no aparecía.

## Implicaciones de seguridad (subida de ficheros)

| Amenaza (sección 2.5) | Control en este change |
|---|---|
| 1. Fichero demasiado grande (A06) | `Content-Length` y corte en streaming a 5 MiB (C2); nginx a 6 MiB |
| 2. Zip bomb (A06 · A10) | Índice: entradas, tamaño declarado y proporción sin descomprimir (C3). La lectura XML de C5 está acotada por esos mismos límites. Un test comprueba con `tracemalloc` que validar la bomba usa menos de 100 MB |
| 3. `.xlsm`, `.xlsb`, OLE o cifrado (A08) | Firma, OLE, entradas cifradas, partes prohibidas y tipo de contenido principal (C3, C4, C6), sin mirar la extensión ni el `Content-Type` |
| 4. XXE y entidades (A05 · A02) | Búsqueda de `<!DOCTYPE` y `<!ENTITY` en todas las partes XML, solo en UTF-8 (C5), y defusedxml comprobado al arrancar (C7) |
| 7. Path traversal (A01) | El `filename` se ignora, nada se extrae a disco y todo se procesa en memoria (C2) |
| 12. Fugas en los errores (A10) | Motivos fijos en `problem+json`; nunca se repite el contenido de una parte (C5, C8) |
| 17. Registro (A09) | Rechazos con estado, motivo y tamaño, sin nombre ni contenido (C10) |

Todas las comprobaciones fallan cerradas: cualquier excepción inesperada al leer el ZIP se traduce en `415` "el fichero no es un XLSX estándar", nunca en un `500` con detalles, y la cartera nunca se toca antes del análisis.

## Risks / Trade-offs

- **[Riesgo] Un XLSX legítimo con una proporción > 100:1** (hojas casi vacías muy comprimibles) → la sección 2.5 justifica el umbral con proporciones reales de 5:1 a 15:1. Si aparece un caso, se ajusta el umbral en un change.
- **[Riesgo] Un `<!DOCTYPE` dentro de un texto legítimo de una celda** → en las partes XML aparece escapado como `&lt;!DOCTYPE`, así que la búsqueda por bytes no lo confunde.
- **[Riesgo] El directorio central miente a la baja** sobre `file_size` → `ZipFile.open` corta en el tamaño declarado y el CRC falla. Eso se trata como `415` (fallo cerrado).
- **[Sacrificio] El `501` temporal es comportamiento observable que ninguna spec describe.** Desaparece con BE-01b, y lo documenta la sección 4 del readme mientras exista.

## Migration Plan

1. Se despliega con `docker compose up --build`. Hay dependencias nuevas en la imagen, pero ni variables ni cambios de esquema.
2. **Rollback:** revertir el commit. La ruta no deja estado.
