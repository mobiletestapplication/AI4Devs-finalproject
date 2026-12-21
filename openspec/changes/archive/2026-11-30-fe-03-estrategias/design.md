# Design

## Context

Ver proposal.md (Why). Estado de partida:

- **App:** `App.tsx` pinta la marca y una lista de cinco `<li>` sin acción en la cabecera, `AvisoLegal` (`<p role="note" class="aviso-legal">`) y una única `<main>` con `PantallaCartera`. Todo lo de datos pasa por TanStack Query con la clave común `['cartera', …]`, que una importación correcta invalida entera.
- **API ya disponible:** `GET /api/estrategias`, `/{id}/senales` y `/{id}/senales/{ticker}/historico` (BE-04), `GET /api/cartera/rentabilidad/twr` (BE-03) y `GET /api/cartera/posiciones` (BE-07), con tipos generados en `shared/api/esquema.ts`. Los errores `400` llevan `errores[{ubicacion, campo, motivo}]`.
- **Formato:** la Watchlist formatea USD y % con `en-US` (`$1,234.50`, decisión W6 de fe-01). Los textos de la spec de rentabilidad usan la coma decimal ("SPY: 10,00 %", "+11,00 pp").
- **CSP de nginx:** `style-src 'self'`: sin atributos `style` en el marcado ni `<style>` en línea. React asigna estilos con la API CSSOM (`element.style`), que sí se admite.
- **Fronteras:** ESLint `import/no-restricted-paths` impide que una feature importe otra; lo común va en `shared/`. Las vistas de `estrategias` y `rentabilidad` necesitan datos de la cartera (posiciones) y la estrategia seleccionada la usan varias features.
- **Pila de gráficos del readme:** Recharts para barras y curvas base 100, Lightweight Charts para precio con indicador.

## Goals / Non-Goals

**Goals:**
- Que cada pestaña sea una vista independiente con su propia dirección, accesible con teclado y con el botón Atrás.
- Reutilizar la caché de TanStack Query: cambiar de pestaña no repite peticiones y una importación nueva actualiza todas las vistas.
- Que los gráficos funcionen bajo la CSP estricta sin relajarla.

**Non-Goals:**
- Un enrutador completo, rutas anidadas o carga diferida de vistas.
- Estado global fuera de TanStack Query y de un contexto para la estrategia.

## Decisions

### F1. Pestañas con enrutado por hash

```mermaid
flowchart TB
    A[App] --> P[AvisoLegal]
    A --> T["Pestanas (role=tablist)"]
    A --> E[EstrategiaProvider]
    T -->|"location.hash = #/rentabilidad"| V{vista activa}
    V --> C[PantallaCartera]
    V --> R[VistaRentabilidad]
    V --> S[VistaEstrategias]
    V --> B["VistaPendiente: Backtesting"]
    V --> X["VistaPendiente: Recomendaciones"]
```

- **Dirección:** `#/cartera` (por defecto, también sin hash o con un hash desconocido), `#/rentabilidad`, `#/estrategias`, `#/backtesting` y `#/recomendaciones`. Un hook `useVista()` lee `location.hash`, escucha `hashchange` y expone `ir(vista)`, que asigna el hash: el navegador añade la entrada al historial y el botón Atrás funciona sin más código.
- **Estructura (patrón WAI-ARIA de pestañas):** `<nav aria-label="Secciones">` con un `role="tablist"` de `<button role="tab" aria-selected aria-controls id>` y un `role="tabpanel" aria-labelledby` con la vista. Activación **automática**: las flechas izquierda y derecha mueven el foco y activan la pestaña (con vuelta de la última a la primera), Inicio y Fin van a los extremos y solo la pestaña activa está en el orden de Tab (`tabIndex` 0 y −1 en el resto).
- **Posición:** `<Pestanas />` se renderiza inmediatamente después de `<AvisoLegal />`; la cabecera deja solo la marca.
- **Solo la vista activa está montada.** Los datos no se pierden al cambiar porque viven en la caché de Query (`staleTime` de 60 s); el estado local de una vista (por ejemplo el filtro de la Watchlist) sí se reinicia.

- **Alternativa descartada:** `react-router`. Cinco vistas estáticas y sin parámetros no justifican otra dependencia ni su configuración de rutas; el hash además no necesita que nginx reescriba rutas hacia `index.html`.
- **Alternativa descartada:** rutas de ruta (`/estrategias`) con la API de historial. Exige la regla `try_files` de nginx para cada una y un manejo de `popstate` propio, sin ventaja para una cartera de un solo usuario.
- **Sacrificio:** las direcciones llevan `#`.

### F2. La estrategia seleccionada se comparte con un contexto

`EstrategiaSeleccionadaProvider` (en `app/`, sobre las pestañas) guarda `{ id, parametros }` en memoria, con `rsi` y sus valores por defecto al empezar, y expone `elegir(id, parametros)`. Solo se guardan combinaciones **ya validadas**: el formulario de la vista Estrategias conserva localmente lo que la persona escribe y solo llama a `elegir` cuando todos los campos son válidos, de modo que mientras haya un error no se recalculan las señales (escenario "Parámetro no válido") y el resto de vistas nunca ve una estrategia inválida.

- La estrategia vive durante la sesión de la pestaña del navegador y se pierde al recargar. No se persiste en `localStorage` (fuera de alcance).
- **Frontera:** el contexto vive en `shared/estrategia/` para que `backtesting`, `recomendaciones` y `rentabilidad` puedan leerlo sin importar `features/estrategias`.
- **Alternativa descartada:** pasar la estrategia por la URL (`#/estrategias?id=rsi&periodo=21`). Compartible, pero convierte el hash en estado de la aplicación y el escenario pide que otra sección la use, no que se pueda enlazar.

### F3. Vista Estrategias

- **Consultas** (`features/estrategias/consultas.ts`): `useEstrategias()` con clave `['estrategias']` (el catálogo no depende de la cartera); `useSenales(id, parametros)` con `['cartera', 'senales', id, parametros]`; `useHistorico(id, ticker, parametros)` con `['cartera', 'historico', …]`. Las dos últimas cuelgan de `['cartera']` y se invalidan al importar.
- **Selector:** un `<select>` con las estrategias del catálogo y, por parámetro, un `<input type="number">` con `min`, `max` y paso 1 tomados del catálogo. Se valida en el cliente (entero, rango y la coherencia `sobreventa < sobrecompra` y `media_corta < media_larga`) con los mismos textos que da la API ("debe estar entre 2 y 100", "la media corta debe ser menor que la larga") y el error se pinta junto al campo con `aria-invalid` y `aria-describedby`. Un `400` de la API en `errores[].campo` se pinta junto a ese campo.
- **Tabla de señales:** una fila por ticker, con la señal como etiqueta (Compra verde, Venta roja, Mantener gris, "Sin datos suficientes" atenuada; nunca solo con color), intensidad, valor del indicador (`RSI` o `media corta / media larga`) y `desde`. La fila es un `<button>` dentro de la celda del ticker para que se elija con teclado.
- **Gráfico del ticker** (`GraficoTicker.tsx`): al elegir una fila se pide el histórico y se dibuja con Lightweight Charts: la serie de precio de cierre en el panel superior, el indicador en el panel inferior (RSI con líneas de sobreventa y sobrecompra, o las dos medias) y marcas de Compra (flecha verde bajo) y Venta (flecha roja sobre) en `cambios`. La creación del gráfico va en un único módulo (`crearGrafico`) que `GraficoTicker` recibe por propiedad, para sustituirlo por un doble en los tests de jsdom, que no tiene canvas.
- El aviso legal ya está sobre las pestañas y sigue visible en cualquier vista; no se repite.
- **Alternativa descartada:** pedir el histórico de todos los tickers al abrir la vista. Es una petición por ticker con su calentamiento; solo se pide el del elegido.

### F4. Vista Rentabilidad: tabla por posición con total

`TablaRendimiento` usa `usePosiciones()` (ya existe): una fila por posición, abiertas y cerradas, con ticker, estado, **coste de compra** (`cantidad × precio_compra`), precio de referencia, Rendimiento USD y Rendimiento %, y una fila final **Total**:

- Rendimiento USD total = Σ `rendimiento_usd` de las posiciones con precio.
- Rendimiento % total = Σ `rendimiento_usd` ÷ Σ coste de compra de **esas mismas** posiciones × 100 (+200 y −100 sobre 1.000 y 2.000 USD → +100,00 USD y +3,33 %).
- Una posición sin precio muestra `—` con su motivo, no entra en el total y bajo la tabla se lee "N posición(es) sin precio no incluida(s) en el total".
- **Aritmética en el frontend:** es una suma de importes ya redondeados a 2 decimales por el backend y un cociente, que se hace en **céntimos enteros** (`Math.round(x × 100)`) para que no se acumule error de `float`. El coste se calcula como `cantidad × precio_compra` (hasta 6 decimales cada uno) y se redondea al céntimo; el error máximo es de medio céntimo por fila, muy por debajo del segundo decimal del porcentaje.
- Colores y signo como la Watchlist (`+` y `−`, verde y rojo). Los importes y porcentajes de esta tabla van **con coma decimal y sufijo USD** ("+100,00 USD", "+3,33 %"), como escriben los escenarios de la spec; la Watchlist mantiene su formato `en-US`. La tabla comparte `tendencia` con la Watchlist pero no el componente: la Watchlist ordena, filtra y lleva plusvalía, esta lleva coste y total.
- Sin cartera, un mensaje que remite a la pestaña Cartera.
- **Alternativa descartada:** un campo `coste` y los totales en `GET /api/cartera/posiciones`. Es exacto, pero cambia el contrato de BE-07 y duplica lo que BE-08 dará en el resumen; si BE-08 ofrece estos totales, esta tabla pasa a leerlos y se quita la aritmética del cliente.
- **Alternativa descartada:** reutilizar `WatchlistTable` con una propiedad `conTotal`. Mezcla dos tablas con columnas y ordenación distintas en un componente.

### F5. Vista Rentabilidad: panel de TWR (FE-02)

`PanelRentabilidad` con `useTwr()` (`['cartera', 'rentabilidad', 'twr']`):

- **Indicadores:** TWR acumulada y anualizada en `%` con dos decimales y coma ("21,00 %"), con las fechas de inicio y fin y una ayuda (`<details>` o `title` accesible) sobre qué mide la TWR. Con `twr_anualizada` vacía, "No aplicable (periodo inferior a un año)".
- **Comparación con el índice:** "SPY: 10,00 %" y la diferencia "+11,00 pp" en verde, o con `−` en rojo si es negativa. Con `indice` vacío, "Índice de referencia no disponible" en lugar de sus valores, y el resto sigue.
- **Curvas base 100:** gráfico de líneas de Recharts con la curva de la cartera y la del índice, distinguibles por color **y** por trazo (la del índice discontinua) y con leyenda.
- **Mensual / Semanal:** un selector (dos botones de opción) cambia entre barras y tabla de periodos. Las barras positivas en verde, las negativas en rojo y los periodos parciales con una marca visible (trama y la etiqueta "parcial" en la tabla); los `sin_inversion` van sin barra. La tabla lleva las columnas del índice y de la diferencia.
- **Formato:** `Intl.NumberFormat('es-ES')` en **toda** la vista Rentabilidad (panel y tabla por posición), porque la spec la escribe con coma. La Watchlist de Cartera conserva el `en-US` de fe-01; es una incoherencia conocida entre vistas que se resolverá al unificar el formato de cifras, fuera de alcance.
- **Accesibilidad de los gráficos:** cada gráfico lleva `role="img"` con un `aria-label` que resume los datos, y el contenido equivalente está en la tabla; el color nunca es la única señal.
- **Actualización tras importar:** las claves cuelgan de `['cartera']`, así que una importación correcta las invalida y la vista se recalcula sin recargar.

### F6. Vistas pendientes

`VistaPendiente({ titulo })` muestra un `<h2>` con el título y "Esta sección estará disponible próximamente". Backtesting y Recomendaciones la usan hasta FE-04 y FE-05, que la sustituyen en un punto (el mapa de vistas de `App`).

### F7. Estilos y CSP

Todo con CSS empaquetado por Vite, sin `style=` en el marcado. Recharts y Lightweight Charts asignan estilos desde JavaScript con la API CSSOM, que la CSP admite, y ninguna de las dos inyecta una etiqueta `<style>`. **No se relaja la CSP:** el E2E, que corre contra nginx con la CSP real, comprueba que los gráficos se dibujan y que la consola no recibe violaciones (`securitypolicyviolation`). Las pestañas siguen `DESIGN.md`: texto en versalitas con filete inferior, la activa en negrita con filete grueso de tinta, sin cajas ni sombras; el foco es el contorno de 2 px de siempre.

- **Riesgo conocido:** si alguna versión de las librerías necesitara un estilo en línea, el E2E lo detecta en el mismo PR y habría que fijar la versión o cambiar de librería, no relajar la CSP.

### F8. Tests

- **Vitest (un test por escenario, citado):** pestañas (`navegacion-dashboard`): orden y posición bajo el aviso, una vista por pestaña, flechas, Inicio y Fin, hash y Atrás, aviso visible, vistas pendientes; estrategias: valores por defecto, parámetro no válido sin recalcular, estrategia compartida al navegar, etiquetas de color, detalle de un ticker; rentabilidad: indicadores, cambio de granularidad, colores y parciales, anualizada no aplicable, actualización tras importar, comparación y curvas, índice no disponible, y la tabla con total (filas, abiertas y cerradas, sin precio, colores, sin cartera). Los gráficos se sustituyen por dobles que exponen sus datos.
- **Playwright (contra nginx y la CSP reales):** el recorrido por las cinco pestañas con un `#/…` directo, el gráfico de un ticker con el indicador y las marcas, el panel de rentabilidad con sus curvas, la tabla con total de la cartera de demo (+2.343,10 USD sobre 3.925,63 USD de coste → +59,69 %, a verificar al aplicar) y que no hay violaciones de CSP.

## Implicaciones de seguridad

| Riesgo | Mitigación |
|---|---|
| Datos de la API pintados en pantalla (tickers, motivos, mensajes) | Texto de React, nunca HTML; los tooltips de los gráficos reciben texto, no marcado |
| CSP estricta frente a las librerías de gráficos | Sin `style=` ni `<style>` en el marcado; E2E con la CSP real y control de `securitypolicyviolation` |
| Parámetros de la estrategia | Validados en el cliente con los rangos del catálogo y de nuevo en la API (`400`); nunca se interpolan en HTML |
| Nuevas dependencias | `recharts` y `lightweight-charts` entran en `npm audit` con el resto; versiones exactas por el lock |
| Hash como entrada | Solo se admiten los cinco valores de la lista; cualquier otro cae en Cartera y no se refleja en la página |

## Risks / Trade-offs

- **[Riesgo] jsdom no tiene canvas** → los gráficos se prueban con dobles en Vitest y de verdad en el E2E.
- **[Riesgo] Peso del paquete** (dos librerías de gráficos): con todo en un único `index-*.js` pasó de 239 kB a 892 kB (265 kB gzip). **Se cargan las vistas Estrategias y Rentabilidad con `import()` dinámico** (`React.lazy` y `Suspense` en `App`): el paquete inicial queda en 244 kB y cada vista trae su parte (182 kB y 467 kB) al abrirla. La CSP no cambia, porque los trozos salen de `/assets` (`script-src 'self'`).
- **[Sacrificio] El estado local de una vista se pierde al cambiar de pestaña** (filtro de la Watchlist, ticker elegido en Estrategias) → los datos sí se conservan en Query; mantenerlo montado costaría memoria y complicaría el foco.
- **[Sacrificio] La estrategia elegida no sobrevive a recargar** (F2).
- **[Riesgo] La tabla de Rentabilidad duplica la de la Watchlist** → se comparten las funciones de formato y `usePosiciones`; el coste es una tabla más pequeña.

## Migration Plan

Sin migraciones ni cambios de API. `docker compose up --build` reconstruye la imagen web con las dos dependencias nuevas. **Rollback:** revertir el commit; los datos no cambian.
