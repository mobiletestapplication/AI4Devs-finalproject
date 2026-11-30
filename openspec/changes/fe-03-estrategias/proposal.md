# Proposal: fe-03-estrategias

## Why

Hoy el dashboard es una sola pantalla: la carga del fichero y la Watchlist. La navegación es una lista de cinco etiquetas sin función, y las secciones que ya tienen backend (rentabilidad TWR, estrategias y señales) no se pueden ver. Con BE-03, BE-04 y BE-05 cerrados, FE-03 es el primer ticket de pantalla que añade una segunda vista, así que es el momento de convertir las pestañas en vistas reales dentro de la misma página y de que la persona vea cada sección por separado.

Cubre el **ticket FE-03** (F3, HU-3), absorbe el **ticket FE-02** (F2, HU-2: panel de rentabilidad) por decisión del usuario, y añade la navegación entre vistas, que no pertenece a ningún ticket del backlog.

## What Changes

- **Pestañas reales** bajo el aviso legal: Cartera, Rentabilidad, Estrategias, Backtesting y Recomendaciones; una vista a la vez, sin recargar, con teclado, enlace directo (`#/estrategias`) y botón Atrás. La cabecera conserva solo la marca. **Cartera** mantiene la funcionalidad actual (carga y Watchlist).
- **Vista Estrategias (FE-03):** selector de estrategia con parámetros validados contra los rangos del catálogo, tabla de señales por ticker (etiqueta de color, intensidad, valor del indicador y fecha desde la que se mantiene) y, al elegir un ticker, gráfico del precio del último año con el indicador en un panel inferior y marcas de Compra y Venta. La estrategia y sus parámetros se comparten con el resto de vistas durante la sesión.
- **Vista Rentabilidad (FE-02):** panel de TWR con acumulada, anualizada, fechas, ayuda, comparación con el índice y su diferencia en pp, curvas base 100, selector Mensual/Semanal con gráfico de barras y tabla; **y** una tabla de rendimiento por posición, abiertas y cerradas, con una fila **Total** (Rendimiento USD y Rendimiento %).
- **Vistas Backtesting y Recomendaciones:** de momento un marcador "Esta sección estará disponible próximamente"; las llenan FE-04 y FE-05.
- **Dependencias del frontend:** `recharts` (barras y curvas) y `lightweight-charts` (precio con indicador), las del stack del readme.
- **E2E** de las pestañas, del gráfico de un ticker y de la tabla con total, y los pendientes `[FE-02]` y `[FE-03]` salen de `escenarios_pendientes.toml`.

## Capabilities

### New Capabilities

- `navegacion-dashboard`: pestañas, vistas por separado, cambio con ratón, teclado y enlace directo, y vistas pendientes.

### Modified Capabilities

- `rentabilidad-twr`: se añade "Rendimiento por posición con total en pantalla". Los requisitos "Panel de rentabilidad en pantalla" (FE-02) y los de `estrategias-indicador` de pantalla ("Selección de estrategia en pantalla" y "Tabla y gráfico de señales en pantalla", FE-03) ya están en las specs vivas y este change los implementa sin cambiarlos.

## Decisiones del usuario registradas

- La vista Rentabilidad incluye la tabla con total **y** el panel de TWR.
- **Recomendaciones** queda como marcador. Para cuando se construya (BE-06 y FE-05): una vista con **el top 10 de operaciones, de Compra y Venta mezcladas** (10 en total, ordenadas por intensidad, como fija la spec de recomendaciones) y **un breve resumen del indicador técnico** que respalda cada una (el `motivo`, por ejemplo "RSI(14) = 22, por debajo de 30").
- **Backtesting** queda como marcador hasta FE-04.

## Fuera de alcance

- **Backtesting y Recomendaciones en pantalla** (FE-04 y FE-05, con BE-06 para esta última).
- **La cabecera de resumen y la descarga del ejemplo** (FE-06, con BE-08).
- **Una rentabilidad por posición distinta del rendimiento** (TWR de una posición): el backend solo calcula la TWR de la cartera; la tabla usa el rendimiento de `GET /api/cartera/posiciones`.
- **Persistir la estrategia elegida** al recargar la página: vive solo durante la sesión de la pestaña, en memoria.
- **Cambios en la API:** `GET /api/estrategias`, `/senales`, `/historico`, `GET /api/cartera/posiciones` y `/rentabilidad/twr` se consumen tal como están.

## Impact

- **Frontend:** `app/` (pestañas, enrutado por hash, contexto de la estrategia), `features/estrategias/` y `features/rentabilidad/` (vistas, consultas y gráficos), `features/cartera/` (sin cambios de funcionalidad, algo de formato compartido), `shared/ui/` (pestañas y marcador de vista pendiente). Dependencias nuevas: `recharts` y `lightweight-charts`.
- **Estilos y CSP:** pestañas y gráficos con CSS empaquetado; la CSP de nginx (`style-src 'self'`) no admite estilos en línea, y se comprueba con el E2E que ninguna de las dos librerías los necesita.
- **Tests:** Vitest por escenario con los gráficos simulados (jsdom no tiene canvas); Playwright para lo que solo se ve en un navegador real.
- **Documentación:** readme (1.3, 2.6 y backlog: FE-02 y FE-03 hechos), `DESIGN.md` (pestañas) y capturas.
- **Sin cambios** de backend, esquema ni Docker.
