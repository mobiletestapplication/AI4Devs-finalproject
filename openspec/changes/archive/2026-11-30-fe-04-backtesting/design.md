# Design: fe-04-backtesting

## Context

BE-05 expone `POST /api/backtests` (límite 10/min) y devuelve en una sola respuesta la cartera real, las estrategias simuladas, las líneas base, la comparativa ordenada, el aviso de sesgo y las mejoras. FE-03 dejó la estrategia elegida en un contexto compartido (`shared/estrategia/`), las vistas con carga diferida en `App.tsx`, Recharts para curvas y el formato `es-ES` dentro de `features/rentabilidad`. La CSP es `style-src 'self'`: sin `<style>` ni atributos `style` en línea.

## Decisiones

**G1. El resultado vive en la caché de TanStack Query.** La mutación guarda la respuesta con `setQueryData(['cartera','backtest'], …)` y la vista la lee con un `useQuery` deshabilitado. Así sobrevive al cambio de pestaña (la vista se desmonta) sin estado global nuevo. Al importar una cartera se invalida la familia `['cartera', …]`; una consulta deshabilitada se marca como invalidada pero conserva el dato, y eso activa el aviso "La cartera ha cambiado desde este resultado; ejecútalo de nuevo". No se persiste al recargar.

**G2. La ordenación se hace en el cliente.** El selector de criterio (TWR, Sharpe, Calmar, drawdown) reordena sin otro POST, para no gastar el límite de 10/min. Reglas replicadas del backend: TWR usa la anualizada, o la acumulada si el periodo es menor de un año; Sharpe y Calmar de mayor a menor; drawdown, el menos negativo primero; los valores nulos van al final. Si el criterio no se puede calcular para ninguna fila, se ordena por TWR y se avisa. Primer POST con `orden: 'twr'`; la respuesta trae `orden_aplicado`.

**G3. Tabla comparativa.** Filas: cartera real, cada estrategia (la seleccionada marcada) y cada línea base con la etiqueta "Línea base". Columnas: TWR acumulada y anualizada, máx. drawdown, % aciertos, factor de beneficio, volatilidad, exposición, Sharpe, Calmar y operaciones. Un valor no disponible se muestra `—` con el motivo de `metricas.motivos` como texto accesible; una línea base no disponible muestra su `motivo`. La mejor fila del criterio se destaca con una marca de texto, no solo con color. Cada cabecera lleva una ayuda breve y un glosario en `<details>`.

**G4. Curvas con Recharts.** Una línea por serie (real, estrategias, líneas base) en base 100. Las líneas base van discontinuas y cada serie tiene un grosor/trazo propio, para que no dependa solo del color. La leyenda es interactiva: pulsar oculta o muestra la serie. Los colores de series salen de tokens nuevos en `DESIGN.md`. Se reutiliza el patrón de `GraficoCurvas` de Rentabilidad pasando los datos ya preparados.

**G5. Mejoras, operaciones y avisos.** Lista de propuestas de mejora tal como llegan. Tabla de operaciones simuladas de la estrategia seleccionada (la real y las líneas base no tienen). El aviso de sesgo es un `<details>` con los tickers y sus dos fechas (`inicio_simulacion`, `primera_compra`); el aviso fijo "Las rentabilidades pasadas no garantizan rentabilidades futuras" va siempre visible.

**G6. Ejecución y errores.** Botón "Ejecutar backtest" con la estrategia y parámetros del contexto compartido; mientras corre muestra progreso y queda deshabilitado. Errores: `503` mensaje con "Reintentar"; `409` remite a la pestaña Cartera; `422` lista los tickers sin histórico; `429` muestra los segundos de `reintentarEn`. Se usa `pedir` con cuerpo JSON `{estrategia, parametros, orden}`; el reintento automático solo cubre fallos de red (`reintentarSoloFallosDeRed`).

**G7. Código compartido.** El formato `es-ES` y los colores de gráfico pasan de `features/rentabilidad` a `shared/ui/` para que las dos funcionalidades los usen sin importarse entre sí.

**G8. Pruebas.** Vitest por escenario con títulos literales `capability::Requirement::Scenario`. E2E nuevos en el proyecto `vistas` (ampliando su `testMatch`): backtest real con la cartera de demo y comprobación de la CSP; el `429` se provoca lanzando POSTs por HTTP hasta superar el límite y pulsando el botón. Los E2E reinician la API antes (`preparar.ts`) para no heredar contadores.

## Riesgos

- **Duplicar la ordenación del backend:** si cambian las reglas, divergen. Se cubre con tests con casos de empate y nulos y se deja un comentario con la referencia.
- **Límite de 10/min en E2E:** una ejecución repetida puede dar `429`; los tests reinician la API y no se ejecutan en paralelo.
- **Tamaño del bundle:** la vista va con carga diferida, como Estrategias y Rentabilidad.
