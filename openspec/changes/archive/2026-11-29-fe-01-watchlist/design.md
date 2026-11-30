# Design

## Context

Ver proposal.md (Why). Estado actual que condiciona el diseño:

- `frontend/src/features/cartera/FormularioSubida.tsx` (be-01b) gestiona selección con el explorador, comprobación en pantalla (`comprobarFichero.ts`), envío con `fetch` (`api.ts`) y el pintado de `201`, `422`, `413`, `415`, `429` y `500` como texto. Sus tests de Vitest ya citan "Selección con el explorador de archivos" y "Marcado en una celda".
- `shared/api/problema.ts` traduce `application/problem+json`; los tipos de `api.ts` están escritos a mano.
- `GET /api/cartera/posiciones` (BE-07) devuelve una lista vacía sin cartera y, por posición: `ticker`, `estado` (`abierta`/`cerrada`), `cantidad`, `fecha_compra`, `precio_compra`, `fecha_venta`, `precio_venta`, `precio_referencia`, `fecha_referencia`, `dias_tenencia`, `rendimiento_usd`, `rendimiento_pct`, `plusvalia`, `motivo`. Los importes llegan como números JSON con 2 decimales.
- ESLint `import/no-restricted-paths` impide que una feature importe de otra; lo común va en `shared/`.
- No existe `FECHA_ACTUAL_FIJA`: el reloj es siempre `RelojNuevaYork`. El proveedor de ficheros sí existe (`PROVEEDOR_PRECIOS=ficheros`) con los CSV de `app/recursos/precios-demo/`.
- El script de trazabilidad solo lee pytest y Vitest (`--vitest`).

## Goals / Non-Goals

**Goals:**
- Reutilizar la lógica de be-01b (comprobación, lectura de problemas, formato), sin reescribirla.
- Que la Watchlist muestre exactamente lo que calcula el backend: el frontend no recalcula rendimiento ni plusvalía.
- E2E deterministas: sin Yahoo y con fecha fija.

**Non-Goals:**
- Enrutado entre pestañas (no hay otras pantallas todavía).
- Estado global fuera de TanStack Query.

## Decisions

### W1. Piezas y flujo

```mermaid
flowchart LR
    subgraph app
        App[App.tsx + QueryClientProvider]
    end
    subgraph features/cartera
        Pantalla[PantallaCartera]
        Zona[ZonaCarga]
        Dialogo[DialogoSustitucion]
        Tabla[WatchlistTable]
        Consultas[consultas.ts: usePosiciones, useImportar]
    end
    subgraph shared/api
        Tipos[esquema.ts generado]
        Cliente[cliente.ts]
        Problema[problema.ts]
    end
    App --> Pantalla
    Pantalla --> Zona & Tabla
    Zona --> Dialogo
    Zona & Tabla --> Consultas
    Consultas --> Cliente --> Tipos
    Cliente --> Problema
    Cliente -->|GET /api/cartera/posiciones| API[(API)]
    Cliente -->|POST /api/cartera/importacion| API
```

`PantallaCartera` decide entre estado vacío (lista vacía), carga y tabla. `ZonaCarga` es la evolución de `FormularioSubida` (se renombra el componente y se conservan sus tests, que siguen citando los mismos escenarios).

- **Alternativa descartada:** un componente de carga nuevo junto al antiguo. Duplicaría la comprobación y el pintado de errores, que ya están probados.

### W2. Arrastrar y soltar con la API nativa

`dragover`/`drop` sobre la zona, con el mismo `comprobarFichero` que el explorador; solo se toma el primer fichero. El botón "Seleccionar fichero" sigue siendo el control accesible por teclado; la zona de arrastre es un añadido para ratón.

- **Alternativa descartada:** `react-dropzone`. Una dependencia más para dos eventos; la nativa basta y no amplía la superficie de `npm audit`.
- **Sacrificio:** no hay arrastre en móviles táctiles; allí se usa el botón.

### W3. Confirmación de sustitución antes de enviar

Si la consulta de posiciones tiene al menos una fila, pulsar "Importar" abre un `<dialog>` nativo (`showModal`, foco atrapado y `Escape` para cancelar) con "La cartera actual será sustituida" y los botones "Sustituir" y "Cancelar". Solo "Sustituir" envía la petición. Sin cartera, se importa directamente.

- **Alternativa descartada:** `window.confirm`. No se puede maquetar ni probar bien con Playwright, y su texto lo pone el navegador.
- **Alternativa descartada:** preguntar al soltar el fichero. La persona aún puede cambiar de fichero; preguntar al enviar evita un diálogo inútil.

### W4. TanStack Query y la clave común

- `usePosiciones` → `useQuery({ queryKey: ['cartera', 'posiciones'] })`.
- `useImportar` → `useMutation`; en `onSuccess`, `invalidateQueries({ queryKey: ['cartera'] })`. Las consultas futuras de rentabilidad, señales y recomendaciones se registrarán bajo `['cartera', …]` y quedarán invalidadas sin tocar este código.
- Un `422`, `413`, `415` o `429` **no** invalida: la Watchlist sigue mostrando la cartera anterior, que es lo que pide el escenario "Carga con errores".
- `retry: false` en la mutación (una importación no se repite sola) y `retry: 1` en la consulta.

- **Alternativa descartada:** invalidar claves concretas una a una. Cada ticket futuro tendría que acordarse de añadir la suya.

### W5. Tipos generados desde el OpenAPI

- `backend/app/scripts/exportar_openapi.py` escribe `app.openapi()` en `frontend/src/shared/api/openapi.json` sin arrancar la base de datos.
- `npm run tipos` ejecuta `openapi-typescript` sobre ese fichero y genera `shared/api/esquema.ts`; ambos se versionan.
- `cliente.ts` usa `components['schemas']['PosicionRespuesta']` y los tipos de la importación; `api.ts` de be-01b pasa a usar los generados y se borra su interfaz manual.
- **CI:** el job `frontend` regenera los dos ficheros y falla con `git diff --exit-code` si cambian. El OpenAPI se exporta en un paso con `uv` del mismo job.

- **Alternativa descartada:** generar los tipos desde la API en marcha. Haría depender el job `frontend` de una base de datos.
- **Alternativa descartada:** `openapi-fetch`. Con dos llamadas, el cliente propio es más corto y mantiene el tratamiento de errores de `problema.ts`.

### W6. Tabla Watchlist con TanStack Table

- Columnas: ticker, estado, cantidad, precio de compra, precio de referencia, rendimiento USD, rendimiento %, plusvalía. Orden inicial: el del fichero (el de la API).
- **Ordenación:** `getSortedRowModel`; cada cabecera es un `<button>` dentro del `<th>` con `aria-sort`. El primer clic ordena descendente en las numéricas y ascendente en las de texto, el segundo invierte. Las flechas izquierda y derecha mueven el foco entre cabeceras (manejo con teclado del E2E). Las filas sin precio van siempre al final.
- **Filtro:** grupo de tres botones de opción (Todas, Abiertas, Cerradas) sobre `estado`, por defecto Todas.
- **Formato** (`formato.ts`, `Intl.NumberFormat('en-US')`): USD con 2 decimales; % con 2 decimales; signo `+` y `−` (U+2212) explícitos; clase `positivo` (verde) o `negativo` (rojo); el cero sin signo y sin color. El color nunca es la única señal: el signo siempre aparece.
- **Plusvalía:** etiqueta `Short-Term` o `Long-Term` con estilos distintos (borde y fondo), no solo color.
- **Sin precio:** `—` en precio de referencia y en los dos rendimientos, envuelto en un elemento enfocable con `title` y `aria-describedby` hacia el texto del motivo, para que el motivo se vea al pasar el cursor y lo lea un lector de pantalla.
- Importes: el JSON trae números con 2 decimales que solo se formatean para mostrarlos; el frontend no hace aritmética con ellos (la exactitud es del backend con `Decimal`). La cantidad se muestra con hasta 6 decimales.

- **Alternativa descartada:** tabla escrita a mano. TanStack Table es parte del stack declarado y la usarán FE-02 y FE-05.

### W7. `FECHA_ACTUAL_FIJA` en el backend

- Nuevo ajuste opcional `fecha_actual_fija: datetime.date | None`. Si está definido, `obtener_reloj` devuelve `RelojFijo` (en `adapters/reloj.py`), cuyo `ahora()` es esa fecha a las 17:00 de Nueva York (sesión ya cerrada, design de BE-02) y cuyo `hoy()` es la fecha.
- Solo `compose.e2e.yaml` la define; `compose.yaml` y `.env.example` no la mencionan.
- **Alternativa descartada:** congelar el reloj del contenedor (libfaketime). Más frágil y dependiente de la imagen.
- **Sacrificio:** una variable de configuración que en producción nunca se usa; se mitiga con un test que comprueba que sin ella el reloj es `RelojNuevaYork`.

### W8. E2E con Playwright

- `compose.e2e.yaml` (sobre `compose.yaml`): `PROVEEDOR_PRECIOS=ficheros`, `FECHA_ACTUAL_FIJA` igual a la última fecha de los CSV de demo, base de datos sin volumen persistente y `web` en `http://localhost:8080`.
- Los XLSX del E2E (válido, con errores por fila, con `<img src=x onerror=alert(1)>` en una celda, y uno de sustitución) se generan en `globalSetup` llamando a `uv run python -m tests.fixtures.e2e <dir>` en `backend/`, que reutiliza el generador de `tests/fixtures/generar.py`. No se versionan binarios.
- Tests en `frontend/e2e/`, cada título empieza por el identificador del escenario: pasos 1 (estado vacío), 2 (carga correcta), 7 (errores con la cartera anterior intacta) y 8 (confirmación de sustitución); "Marcado en una celda" (el texto se ve literal y `page.on('dialog')` no recibe ningún `alert`); y un recorrido solo con teclado (Tab, Enter, flechas en las cabeceras).
- Los tests se ejecutan en serie (`workers: 1`) porque comparten la única cartera.
- **CI:** job `e2e` que depende de `backend-tests`, `frontend` y `backend-calidad`; levanta el compose, espera al healthcheck, ejecuta Playwright con Chromium y sube traza, vídeo y capturas si falla. Genera `playwright.json` (reporter JSON).
- **Trazabilidad:** `tests/trazabilidad.py --playwright <json>`. En `backend-calidad` no hay Playwright, así que la lista se obtiene con `npx playwright test --list --reporter=json`, que no lanza el navegador; así el script sigue en ese job.

- **Alternativa descartada:** E2E contra `vite dev` y la API con uvicorn. No probaría nginx ni la imagen real, que es lo que entrega la demo.
- **Alternativa descartada:** Cypress. El readme fija Playwright.

### W9. Pantalla y estilos

Se sigue `DESIGN.md` y la superficie de `.impeccable/` del formulario, ampliada a la Watchlist: tipografía y tokens existentes en `shared/ui/base.css`, tabla con números alineados a la derecha y cifras tabulares. La invitación del estado vacío dice "Carga tu fichero de posiciones para ver la Watchlist".

## Implicaciones de seguridad

- **Subida:** la comprobación en pantalla sigue siendo una ayuda, no una defensa; las defensas son las del backend (BE-01a). Arrastrar no cambia nada: el fichero pasa por la misma comprobación y por el mismo `FormData`.
- **Salida:** todo lo que viene de la API (tickers, motivos, mensajes de error) se pinta como texto de React. El tooltip usa el atributo `title` y texto, nunca `dangerouslySetInnerHTML`. El E2E de "Marcado en una celda" lo comprueba en el navegador real.
- **`FECHA_ACTUAL_FIJA`:** no expone nada; solo cambia la fecha de cálculo. No se documenta en `.env.example` para que no se active por error.

## Risks / Trade-offs

- **[Riesgo] Los E2E alargan el CI** (construir imágenes y Chromium). → Caché de capas de Docker y del navegador de Playwright; el job corre en paralelo con `seguridad`.
- **[Riesgo] E2E intermitentes por esperas.** → Solo esperas por el estado de la pantalla (`expect(...).toBeVisible()`), nunca `waitForTimeout`; un único worker.
- **[Riesgo] Desfase entre tipos generados y API.** → La comprobación del job `frontend` lo detecta en el mismo PR.
- **[Sacrificio] Números JSON con 2 decimales en lugar de texto decimal:** suficientes para mostrar; si una pantalla futura necesitara aritmética exacta, pediría el valor al backend.

## Migration Plan

Sin migraciones de base de datos. El cambio de `FormularioSubida` a `ZonaCarga` es interno al frontend. Para volver atrás basta con revertir el commit; la API no cambia.
