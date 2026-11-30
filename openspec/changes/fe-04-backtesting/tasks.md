# Tasks: fe-04-backtesting

## 1. Código compartido y diseño

- [x] 1.1 Mover el formato `es-ES` y los colores de gráfico de `features/rentabilidad` a `shared/ui/`, ajustar imports y mantener los tests verdes
- [x] 1.2 Añadir a `DESIGN.md` los tokens de color de las series de los gráficos y definirlos en `base.css`

## 2. API y caché del resultado

- [x] 2.1 Cliente `POST /api/backtests` con `pedir` y cuerpo `{estrategia, parametros, orden}`
- [x] 2.2 Mutación que guarda la respuesta con `setQueryData(['cartera','backtest'])` y lectura con `useQuery` deshabilitado
- [x] 2.3 Detectar el resultado invalidado tras importar una cartera para mostrar el aviso de cartera cambiada

## 3. Comparativa

- [x] 3.1 Ordenación en el cliente por TWR, Sharpe, Calmar y drawdown con nulos al final y reserva a TWR
- [x] 3.2 Tabla comparativa con columnas de riesgo, `—` con motivo, etiqueta "Línea base" y mejor fila marcada con texto
- [x] 3.3 Selector de criterio y ayuda de cada métrica (cabeceras y glosario)

## 4. Curvas, mejoras y avisos

- [x] 4.1 Gráfico de curvas base 100 con líneas base discontinuas y leyenda que oculta y muestra series
- [x] 4.2 Lista de propuestas de mejora y tabla de operaciones simuladas de la estrategia seleccionada
- [x] 4.3 Aviso de sesgo desplegable con tickers y fechas, y aviso fijo de rentabilidades pasadas

## 5. Vista y navegación

- [x] 5.1 `VistaBacktesting` con botón, progreso y errores `503`, `409`, `422` y `429` (con segundos)
- [x] 5.2 Sustituir el marcador de Backtesting en `App.tsx` por la vista con carga diferida; mantener el de Recomendaciones
- [x] 5.3 Actualizar los tests que citan "Backtesting pendiente" (`App.test.tsx`, `e2e/vistas.spec.ts`) al requisito "Vista pendiente de Recomendaciones"

## 6. Pruebas y cierre

- [x] 6.1 Tests Vitest de cada escenario de `backtesting` (pantalla y métricas de riesgo), "Resultado del backtest entre vistas" y "Límite en pantalla"
- [x] 6.2 E2E del backtest con la cartera de demo, CSP y límite `429`; ampliar el `testMatch` del proyecto `vistas`
- [x] 6.3 Quitar el bloque `[FE-04]` de `escenarios_pendientes.toml` y pasar `trazabilidad.py`
- [x] 6.4 Actualizar el readme (1.3, 2.6 y backlog) y las capturas
- [ ] 6.5 Pasar lint, typecheck, `npm run tipos`, Vitest y Playwright; subir y comprobar la CI
