# Tasks

Tickets BE-06 y FE-05 (5 + 5 SP, backlog de la sección 6, Entrega 3), feature F5 e historia HU-5. R1-R9 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario` (`op::` abrevia `operaciones-recomendadas::`) y cumplen la Definition of Done común de la sección 6 del readme. Tanda 1 (grupos 1-4): backend, entregable por API. Tanda 2 (grupos 5-7): frontend. Una tarea de código no se marca hecha sin tests en verde.

## 1. Backend: dominio de las operaciones (HU-5)

- [x] 1.1 Añadir los modelos `OperacionRecomendada`, `AvisoWashSale` y `AvisoFiscal` a `app/domain/modelos.py` y crear `app/domain/recomendaciones.py` con la selección (R6). Verificar con tests unitarios sin BD ni red:
  - `op::Selección de las operaciones recomendadas::Más de 10 candidatas` (15 → 10 de mayor intensidad), `::Menos de 10 candidatas` (3), `::Señales excluidas` (Mantener y "Sin datos suficientes") y `::Empate de intensidad` (`AAPL` antes que `MSFT` con 60);
  - `::Compra sin ATR suficiente` (`cruce-medias` 20/100 con 105 sesiones, menos de 114) y `::Venta sin ATR suficiente` (Vender se recomienda con normalidad);
  - una operación como máximo por ticker y orden total determinista.
- [x] 1.2 Añadir en `recomendaciones.py` el contenido de cada operación, el stop-loss y el objetivo (R3). Confirmar la cuantización contra `domain/metricas.py`. Verificar con tests unitarios con `Decimal` exactos:
  - `op::Contenido de cada operación recomendada::Recomendación de compra` (`AAPL`, RSI 22, 180 USD → "RSI(14) = 22, por debajo de 30") y `::Recomendación de venta` (10 + 5 acciones de `MSFT` → 15);
  - un test del motivo por cada estrategia del catálogo (RSI y las dos medias del cruce);
  - `op::Stop-loss y objetivo de las compras::Niveles de una compra` (100 USD y ATR 2 → 96 y 106) y `::Venta sin niveles`;
  - `op::Selección de las operaciones recomendadas::Compra con ATR igual a cero`: precio plano → ATR 0 → compra excluida (delta de la spec).
- [x] 1.3 Añadir la cantidad sugerida con capital y peso (R3, R4). Verificar con tests unitarios:
  - `op::Cantidad sugerida de las compras::Cantidad con riesgo por defecto` (10.000 USD, 1 %, 100 y 96 → 25, 2.500 USD, 25 %), `::Redondeo hacia abajo` (180 y 170,40 → 10) y `::Riesgo insuficiente para una acción` (cantidad 0 con el motivo y la operación se mantiene);
  - `::Ventas sin cantidad sugerida` (la venta conserva la cantidad abierta) y valor de cartera 0.
- [x] 1.4 Añadir la antigüedad, su etiqueta y el filtro (R5). Verificar con tests unitarios:
  - `op::Antigüedad de la señal::Señal reciente` (lunes 2025-03-03 a viernes 2025-03-07 → 4, nueva) y `::Señal antigua` (30 sesiones, no nueva); 0 si empezó en la última sesión y el límite de 5;
  - `op::Filtro por antigüedad de la señal::Filtro aplicado antes del límite` (12 candidatas, 4 recientes y máximo 5 → exactamente 4) y `::Sin filtro` (10 de mayor intensidad).
- [x] 1.5 Extraer la regla "a 30 días o menos de ser Long-Term" de `domain/comparativa.py` a `domain/posiciones.py` y reutilizarla en el backtest y en el aviso fiscal (R7). Verificar que los tests de BE-05 siguen en verde sin tocarlos y con tests nuevos:
  - `op::Aviso fiscal en las ventas::Posición próxima a Long-Term` (compra 2024-11-15, sesión 2025-10-30 → 2025-11-16) y `::Posición ya Long-Term` (sin aviso);
  - sin ganancia no hay aviso, 31 días no avisa, y con varias posiciones se informa la fecha más próxima.
- [x] 1.6 Añadir el aviso de wash sale (R7). Verificar con tests unitarios:
  - `op::Aviso de wash sale en las compras::Venta con pérdida reciente` (`TSLA`, sesión 2025-03-20, venta 2025-03-03 → 2025-04-03), `::Venta con ganancia` y `::Venta con pérdida antigua` (2025-01-10, sin aviso);
  - el límite de 30 días naturales (venta 30 días antes avisa, 31 no) y varias ventas con pérdida (se informa la más reciente).

## 2. Backend: caso de uso (HU-5)

- [x] 2.1 Extraer de `consultar_senales` la lectura de barras con calentamiento y la evaluación a una función compartida, sin cambiar su resultado (R1, R2). Verificar que los tests de señales (BE-04) siguen en verde sin modificarlos.
- [x] 2.2 Crear `app/application/recomendar_operaciones.py` con la conversión del ATR a `Decimal` en la frontera (R3), el valor de la cartera al último cierre sin ajustar y la sesión de cada operación (R4). Verificar con tests con repositorio, mercado e indicadores falsos:
  - calentamiento `max(estrategia, 114)` en la petición de barras;
  - orden de los errores: estrategia, parámetros y rangos, cartera y proveedor;
  - cartera sin posiciones abiertas → lista vacía; ticker sin barras → no es candidato ni suma al valor de la cartera;
  - la sesión usada de cada operación y `fecha_sesion` de la respuesta (la más reciente).

## 3. Backend: HTTP (HU-5)

- [x] 3.1 Crear `app/api/routers/recomendaciones.py` con `GET /api/recomendaciones`, sus modelos de respuesta y los parámetros `riesgo` (`Decimal`, 0,1-5, defecto 1) y `antiguedad_max` (0-250), y registrarlo en la app (R8). Verificar con tests de integración sobre la ruta real:
  - `op::Consulta de recomendaciones por HTTP::Recomendaciones de una estrategia` (`cruce-medias` 20/100 con esos parámetros en la respuesta), `::Sin candidatas` (`200` y lista vacía), `::Petición no válida` (`400` sin estrategia o con parámetros fuera de rango y `404` si no existe), `::Sin cartera importada` (`409`) y `::Proveedor de mercado no disponible` (`503` con `Retry-After`);
  - `op::Parámetros de riesgo y antigüedad por HTTP::Parámetros indicados` (`rsi`, riesgo 2 y antigüedad 5 → ambos valores en la respuesta), `::Riesgo fuera de rango` (10) y `::Antigüedad no válida` (−1), con los textos de la spec y sin eco del valor recibido;
  - `application/problem+json` y los campos que no aplican a `null`.
- [x] 3.2 Regenerar `openapi.json` con `scripts/` y `esquema.ts` con `npm run tipos` en el mismo commit; verificar que el chequeo de contrato del CI pasa y que `GET /api/recomendaciones` aparece con sus respuestas `400/404/409/503`.

## 4. Backend: cierre de la tanda 1 (HU-5)

- [x] 4.1 Quitar el bloque `[BE-06]` de `backend/tests/escenarios_pendientes.toml` en el mismo commit que los tests. Verificar con `uv run python tests/trazabilidad.py` que los 31 escenarios de BE-06 figuran como cubiertos y que no sobra ni falta ninguno.
- [x] 4.2 Ejecutar `uv run pytest`, `ruff check`, `ruff format --check`, `mypy` y `lint-imports`; el dominio de recomendaciones no importa nada de fuera de `app.domain`. Verificar que los cinco están en verde y que el rendimiento con 20 tickers y 1.000 sesiones es inferior a 2 segundos.

## 5. Frontend: datos y panel (HU-5)

- [x] 5.1 Crear `src/features/recomendaciones/api.ts` y `consultas.ts` con la clave bajo `['cartera']`, el estado de riesgo y el filtro de recientes (R9). Verificar con Vitest: se recalcula al cambiar estrategia, parámetros, riesgo o filtro; una importación invalida; un riesgo fuera de 0,1-5 no lanza la petición.
- [x] 5.2 Crear `VistaRecomendaciones.tsx` y `FilaOperacion.tsx` con su CSS autocontenido y sustituir `VistaPendiente` en `App.tsx` (R9). Verificar con Vitest, con el título del test empezando por el identificador:
  - `op::Panel de operaciones recomendadas en pantalla::Lista de operaciones` (numeradas, etiqueta Comprar verde o Vender roja, barra de intensidad, precio, motivo y, en compras, stop-loss y objetivo);
  - `::Cambio de estrategia` (se recalcula e indica la estrategia aplicada), `::Menos de 10 operaciones` (mensaje del resto de tickers) y `::Ninguna operación` (mensaje de que no hay para esa estrategia hoy);
  - se elimina `VistaPendiente` (y su CSS) y el test `navegacion-dashboard::Vista pendiente de Recomendaciones::Recomendaciones sin construir` de `App.test.tsx` y de `e2e/vistas.spec.ts`, porque el requisito se retira en el delta de `navegacion-dashboard`;
  - fecha de la sesión usada y aviso legal siempre visibles, estados de carga y error (`409`, `503`), título `h1` y secciones `h2`.
- [x] 5.3 Añadir el aviso fiscal y el de wash sale como icono accesible con el texto en `title` y al pulsar (teclado incluido). Verificar con Vitest:
  - `op::Panel de operaciones recomendadas en pantalla::Aviso fiscal visible` (fecha a partir de la cual pasaría a Long-Term);
  - `op::Cantidad, antigüedad y avisos en pantalla::Aviso de wash sale visible` (fecha de la venta con pérdida y fecha sin efecto).
- [x] 5.4 Añadir la cantidad sugerida y el capital, el campo de riesgo, la etiqueta "Nueva" y el filtro "Solo señales recientes". Verificar con Vitest:
  - `op::Cantidad, antigüedad y avisos en pantalla::Compra con cantidad` ("25 acciones · 2.500 USD (25,00 % de la cartera)" y la ayuda del 1 %), `::Cambio del riesgo` (1 % a 2 % → 50 acciones; un valor fuera de rango muestra el error junto al campo y no recalcula) y `::Señales recientes` (`antiguedad_max` 5 y "Nueva" en cada operación);
  - formato es-ES con los helpers de `shared/ui`, sin duplicarlos.

## 6. Frontend: calidad y E2E (HU-5)

- [x] 6.1 Quitar el bloque `[FE-05]` de `escenarios_pendientes.toml` en el mismo commit que los tests y comprobar con `trazabilidad.py` que los 9 escenarios quedan cubiertos (Vitest y Playwright).
- [x] 6.2 Añadir a Playwright, sobre la pila `traide-e2e`, un test del flujo: importar el XLSX de ejemplo, abrir Recomendaciones, ver operaciones y cambiar riesgo y filtro. Si el dataset de ficheros no da 114 sesiones por ticker, ampliar el fixture (no el código). Verificar que no hay desbordamiento horizontal a 390 y 1440 px, como en las demás vistas, y que no hay violaciones de `eslint import/no-restricted-paths`.
- [x] 6.3 Pasar `impeccable-finish-reviewer` sobre la vista con capturas de móvil y escritorio, aplicar las correcciones materiales y registrar `git rev-parse HEAD > .git/pr-frontend-revisado` sobre el commit final (lo exige el hook de `gh pr create`).

## 7. Documentación y cierre (HU-5)

- [x] 7.1 Actualizar el readme: estado de la pestaña (sección de diseño, "hoy están construidas…"), tabla de trazabilidad de la sección 2.3, escenarios pendientes (quedan solo BE-08 y FE-06), tickets BE-06 y FE-05 como hechos y la §7 de prompts si aplica. Verificar con `npx openspec validate --specs --strict` y que el readme no contradice las specs.
- [ ] 7.2 Cerrar el CLAUDE.md si cambia algo no deducible del código (p. ej. la lista de ramas) y ejecutar la suite completa: pytest, Vitest, Playwright y trazabilidad. Verificar los números en el mensaje de commit y que CI pasa en `feature/final-project-sg`.

## Workflow follow-up

- Archivar con `/opsx:archive` tras la tanda 2, con el readme coherente con las specs.
- La entrega en `final-project-sg` requiere subir también esa rama (hoy solo `feature/final-project-sg` está al día).
