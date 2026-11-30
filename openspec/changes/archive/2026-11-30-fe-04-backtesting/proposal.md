# Proposal: fe-04-backtesting

## Why

`POST /api/backtests` (BE-05) ya compara la cartera real con las estrategias y las líneas base, pero la pestaña Backtesting sigue mostrando "Esta sección estará disponible próximamente". FE-04 es el último ticket de pantalla del backtesting (HU-4) y cierra la Entrega 2: la persona podrá ejecutar el backtest con la estrategia que ha elegido en la pestaña Estrategias y ver la comparativa, las curvas, las propuestas de mejora y las operaciones simuladas.

Cubre el **ticket FE-04** (backlog de la sección 6 del readme), feature **F4** e historia **HU-4**. Es solo frontend y E2E: la API no cambia.

## What Changes

- **Vista Backtesting** que sustituye al marcador: botón "Ejecutar backtest" con la estrategia seleccionada (la compartida con la pestaña Estrategias), indicador de progreso y botón deshabilitado mientras se calcula.
- **Tabla comparativa** de la cartera real, cada estrategia y cada línea base (con la etiqueta "Línea base"): TWR acumulada y anualizada, máximo drawdown, porcentaje de aciertos, factor de beneficio, volatilidad, exposición, Sharpe, Calmar y número de operaciones; `—` con el motivo en los valores no disponibles, la mejor fila destacada, una ayuda que explica cada métrica y un **selector del criterio de ordenación** (TWR, Sharpe, Calmar o drawdown) que reordena la tabla sin volver a calcular.
- **Curvas de valor base 100** superpuestas con Recharts, con las líneas base discontinuas y la leyenda interactiva para ocultar y mostrar cada curva.
- **Propuestas de mejora** en lenguaje claro y **operaciones simuladas** de la estrategia que se elija en la comparativa.
- **Aviso de sesgo de selección** desplegable con los tickers comprados después del inicio, y el aviso fijo "Las rentabilidades pasadas no garantizan rentabilidades futuras".
- **Errores:** `503` con "Reintentar", `409` remitiendo a la pestaña Cartera, `422` con los tickers sin histórico y **`429` con los segundos que hay que esperar** (escenario "Límite en pantalla" de `seguridad-api`).
- **El resultado se conserva** al cambiar de pestaña y se avisa de que está desactualizado si se importa otra cartera.
- Lo común (formato `es-ES` y colores de los gráficos) pasa a `shared/ui/`, porque ahora lo usan Rentabilidad y Backtesting.
- **E2E** del backtest y del `429`, y los pendientes `[FE-04]` salen de `escenarios_pendientes.toml`.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `backtesting`: se añade "Resultado del backtest entre vistas". Los requisitos "Sección de backtesting en pantalla" y "Métricas de riesgo en pantalla" ya están en la spec viva y este change los implementa sin cambiarlos.
- `navegacion-dashboard`: la pestaña Backtesting deja de ser una vista pendiente. El requisito "Vistas pendientes de las pestañas" se retira y su parte de Recomendaciones pasa a "Vista pendiente de Recomendaciones" (OpenSpec no permite que un requisito modificado pierda un escenario).

## Fuera de alcance

- **Recomendaciones en pantalla** (FE-05, con BE-06): sigue como marcador.
- **Cabecera de resumen y descarga del ejemplo** (FE-06, con BE-08).
- **Cambios en la API o en el cálculo del backtest:** se consumen tal como están.
- **Elegir otra estrategia o parámetros desde esta vista:** se hace en la pestaña Estrategias y se comparte.
- **Persistir el resultado al recargar la página:** vive en la caché de consultas, en memoria.
- **Cuenta atrás en el botón tras un `429`:** se muestra el mensaje con los segundos; no se bloquea el botón por tiempo.

## Impact

- **Frontend:** `features/backtesting/` (api, consultas, ordenación, tabla comparativa, gráfico, mejoras y operaciones, vista), `shared/ui/` (formato y colores compartidos), `app/App.tsx` (la vista, con carga diferida) y `DESIGN.md` (colores de series de los gráficos).
- **Sin cambios de backend, esquema, dependencias ni Docker.** Recharts ya está instalado.
- **Tests:** Vitest por escenario con títulos literales; Playwright contra nginx y su CSP, con el backtest real sobre la cartera de demo y el `429` por HTTP.
- **Documentación:** readme (1.3, 2.6 y backlog) y capturas.
