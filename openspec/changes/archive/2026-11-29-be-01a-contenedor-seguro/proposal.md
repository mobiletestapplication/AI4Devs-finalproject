# Proposal

## Why

La subida del XLSX es el vector de ataque principal de la aplicación (sección 2.5 del readme). Antes de que BE-01b analice el contenido con openpyxl, cada fichero debe superar una validación del **contenedor** que:
- no lea más de 5 MB;
- no descomprima nada que el índice ZIP declare peligroso;
- rechace por su contenido, y no por la extensión, los libros con macros, objetos, vínculos externos, formato OLE o DTD.

Sin esta capa, una zip bomb, un `.xlsm` renombrado o una entidad XML externa llegarían al analizador.

Es el siguiente ticket del orden acordado. Cierra 9 escenarios de `importacion-cartera` asignados a BE-01a en la lista de pendientes, y deja preparado el generador de fixtures maliciosos que reutilizarán BE-01b y QA-01.

Cubre el **ticket BE-01a** de la Entrega 2, feature **F1** e historia **HU-1** (importación), con los controles 1 a 4 y 7 del mapa de amenazas (OWASP A01, A02, A05, A06, A08 y A10).

## What Changes

- **Ruta `POST /api/cartera/importacion`** (multipart, campo `fichero`):
  - lee el cuerpo en streaming con corte al superar 5 MB, sin `UploadFile` ni ficheros temporales;
  - ignora el nombre del fichero y el `Content-Type` declarado;
  - ya está protegida por los middlewares de SEC-01 (`Host`, origen y 5 peticiones por minuto).
- **Validación del contenedor**, en orden de coste (sección 2.5):
  1. tamaño ≤ 5 MB;
  2. firma ZIP y rechazo de OLE (`D0 CF 11 E0`);
  3. índice ZIP: ≤ 1.000 entradas, ≤ 50 MB declarados descomprimidos, proporción ≤ 100:1 y sin entradas cifradas;
  4. partes prohibidas: macros (`vbaProject`), objetos (`embeddings/`, `activeX/`) y vínculos externos (`externalLinks/`);
  5. cada parte XML sin `<!DOCTYPE` ni `<!ENTITY` y en UTF-8;
  6. `[Content_Types].xml` con el tipo principal de una hoja `.xlsx` estándar.

  Responde `413` o `415` en `problem+json`, con un motivo fijo y sin tocar la cartera.
- **Respuesta temporal `501 Not Implemented`** cuando el fichero supera todas las validaciones del contenedor: el análisis del contenido y la sustitución de la cartera llegan con BE-01b, que sustituye ese `501` por el `201`.
- **Comprobación al arrancar:** la API no arranca si openpyxl no usa defusedxml.
- **Generador de fixtures** `backend/tests/fixtures/generar.py`: construye en memoria, sin versionar binarios, los XLSX válidos y maliciosos de la tabla de la sección 2.6.
- **Log:** una línea por importación rechazada, con código, motivo y tamaño, sin el nombre ni el contenido del fichero.
- **Trazabilidad:** los 9 escenarios de BE-01a salen de la lista de pendientes.

## Capabilities

### New Capabilities
_Ninguna._

### Modified Capabilities
_Ninguna._ Los requisitos y escenarios que implementa este ticket ya están en `importacion-cartera`. El `501` es un estado temporal que BE-01b elimina, y no un requisito, así que el change declara `skip_specs: true`.

## Fuera de alcance

- **Contenido del fichero (BE-01b):** lectura de la primera hoja, cabeceras, tipos de celda, validación por fila, límites de 10.000 filas y 10 s, sustitución de la cartera y `201`.
- **Los escenarios de seguridad-api de la importación** ("Importación desde la propia aplicación" y "Sexta importación en un minuto"). Necesitan el `201`, así que siguen en BE-01b. El límite y el origen ya los aplica SEC-01.
- **La pantalla de carga (FE-01).**
- **Un antivirus o el análisis de los valores de las celdas.** Las celdas no se ejecutan: openpyxl con `data_only=True`, en BE-01b.

## Impact

- **Código nuevo:**
  - `backend/app/api/routers/cartera.py` y `backend/app/api/subida.py`, con la lectura multipart en streaming;
  - `backend/app/application/puertos.py`, con `LectorCartera`, y `backend/app/application/importar_cartera.py`;
  - `backend/app/adapters/xlsx/contenedor.py` y `backend/app/adapters/xlsx/lector_xlsx.py`, con la validación del contenedor y el lector, que en este ticket termina en el `501`;
  - `backend/app/domain/errores.py`, con los errores de fichero;
  - `backend/tests/fixtures/generar.py`.
- **Código modificado:**
  - `backend/app/main.py`, con la ruta y la comprobación de defusedxml;
  - `backend/app/api/errores.py`, que traduce los errores de dominio a HTTP;
  - `backend/app/infrastructure/registro.py`;
  - `backend/tests/escenarios_pendientes.toml`.
- **Dependencias de producción:** `python-multipart`, `openpyxl` y `defusedxml`.
- **API:** aparece `POST /api/cartera/importacion` en el OpenAPI, con `413`, `415` y el `501` temporal documentados.
- **readme:**
  - sección 2.5: umbrales y orden ya descritos, solo se ajustan los detalles de implementación;
  - sección 2.6: fixtures;
  - sección 4: el `501` temporal de la importación.
