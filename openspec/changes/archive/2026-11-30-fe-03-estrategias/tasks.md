# Tasks

Ticket FE-03 (backlog de la sección 6, Entrega 2), feature F3 e historia HU-3, que absorbe FE-02 (F2, HU-2) y añade la navegación entre vistas. F1-F8 remiten a design.md. Las tareas de código citan los escenarios que cubren con `capability::Requirement::Scenario` y cumplen la Definition of Done común de la sección 6 del readme. Es solo frontend y E2E: la API no cambia.

## 1. Frontend: dependencias y base (HU-2, HU-3)

- [x] 1.1 Añadir `recharts` y `lightweight-charts` con versiones exactas del lock y los tipos que hagan falta (F7). Verificar que `npm run typecheck`, `npm run lint` y `npx vitest run` siguen pasando, que `npm audit --audit-level=high` no da vulnerabilidades y anotar el tamaño de `dist/assets/index-*.js` antes y después.
- [x] 1.2 Crear en `shared/ui/` el marcador `VistaPendiente`, y en `shared/estrategia/` el contexto `EstrategiaSeleccionadaProvider` con `{ id, parametros }` en memoria, `rsi` con sus valores por defecto al empezar y `elegir` (F2, F6). Verificar con tests de Vitest: el valor inicial, que `elegir` lo cambia para todos los consumidores y que un consumidor fuera del proveedor falla con un error claro.

## 2. Frontend: pestañas y vistas (HU-2, HU-3)

- [x] 2.1 Crear `app/useVista.ts` (lectura y escritura de `location.hash`, `hashchange` y valor por defecto `cartera`) y `app/Pestanas.tsx` con el patrón de pestañas WAI-ARIA y activación automática (F1). Verificar con tests de Vitest:
  - `navegacion-dashboard::Pestañas del dashboard::Pestañas bajo el aviso legal`: las cinco pestañas en orden, justo después del aviso, Cartera activa y mostrando la Watchlist y el control de carga, y la cabecera solo con la marca;
  - `navegacion-dashboard::Pestañas del dashboard::Una vista por pestaña`: al pulsar Rentabilidad se ve solo esa vista, la pestaña tiene `aria-selected` y no se recarga la página;
  - `navegacion-dashboard::Cambio de pestaña::Navegación con el teclado`: flecha derecha activa la siguiente y tras la última vuelve a la primera, y también la flecha izquierda, Inicio y Fin; solo la pestaña activa está en el orden de Tab;
  - `navegacion-dashboard::Cambio de pestaña::Enlace directo y botón Atrás`: abrir `#/estrategias` muestra Estrategias, y `history.back()` vuelve a la vista anterior; un hash desconocido cae en Cartera;
  - `navegacion-dashboard::Pestañas del dashboard::Aviso legal en todas las vistas` (el aviso está en el DOM antes y después de cambiar de pestaña).
- [x] 2.2 Reorganizar `App.tsx`: marca en la cabecera, `AvisoLegal`, `Pestanas` y el panel de la vista activa, con el mapa vista → componente y `VistaPendiente` para Backtesting y Recomendaciones (F1, F6). Verificar con tests de Vitest:
  - `navegacion-dashboard::Vistas pendientes de las pestañas::Backtesting pendiente` y `::Recomendaciones pendiente`: título y "Esta sección estará disponible próximamente", sin controles;
  - Cartera sigue funcionando como antes: los tests existentes de `PantallaCartera` y `ZonaCarga` pasan sin cambios.
- [x] 2.3 Estilos de las pestañas y de las vistas según `DESIGN.md`, y actualización de `DESIGN.md` y de la superficie de `.impeccable/` (F7). Verificar a mano en el navegador: foco visible, la pestaña activa distinguible sin color, 375 px de ancho con las pestañas en una línea con desplazamiento horizontal contenido, y ningún `style=` en el marcado.

## 3. Frontend: vista Estrategias (HU-3)

- [x] 3.1 Crear `features/estrategias/api.ts` y `consultas.ts` con `useEstrategias`, `useSenales` y `useHistorico` y sus claves (F3). Verificar con tests de Vitest: el catálogo se pide una vez, las señales y el histórico cuelgan de `['cartera']` y un `201` de importación los invalida, y un `400` llega como `Problema` con el campo.
- [x] 3.2 Crear `SelectorEstrategia` con la validación contra los rangos del catálogo (F2, F3). Verificar con tests de Vitest:
  - `estrategias-indicador::Selección de estrategia en pantalla::Valores por defecto`: RSI con 14, 30 y 70 y una descripción de reglas;
  - `estrategias-indicador::Selección de estrategia en pantalla::Parámetro no válido`: media corta mayor que la larga → mensaje junto al campo (`aria-invalid`), sin nueva petición de señales y sin cambiar la estrategia compartida hasta corregirlo;
  - `estrategias-indicador::Selección de estrategia en pantalla::Estrategia seleccionada compartida`: `cruce-medias` con 20 y 100 y, tras ir a otra pestaña, otra vista lee esa estrategia;
  - los límites exactos (2 y 100 se aceptan, 1 y 101 no) y que un `400` de la API se pinta junto al campo.
- [x] 3.3 Crear `TablaSenales` (F3). Verificar con tests de Vitest:
  - `estrategias-indicador::Tabla y gráfico de señales en pantalla::Etiquetas de señal`: Compra, Venta, Mantener y "Sin datos suficientes" con su clase y con el texto (nunca solo color);
  - una fila por ticker con intensidad, valor del indicador (`RSI` o las dos medias) y la fecha desde la que se mantiene, `—` donde no hay;
  - sin posiciones abiertas, un mensaje, y con `409` un mensaje que remite a la pestaña Cartera.
- [x] 3.4 Crear `GraficoTicker` y el módulo `crearGrafico` con Lightweight Charts (F3, F7). Verificar con tests de Vitest con el módulo de gráficos sustituido:
  - `estrategias-indicador::Tabla y gráfico de señales en pantalla::Detalle de un ticker`: al pulsar la fila de `AAPL` se pide su histórico y el gráfico recibe la serie de cierre, el indicador en el panel inferior con los umbrales (RSI) o las medias, y una marca de Compra o Venta por cada cambio;
  - `estrategias-indicador::Tabla y gráfico de señales en pantalla::Aviso legal`: el aviso sigue visible con la vista de Estrategias abierta;
  - el gráfico se destruye al cambiar de ticker y al desmontar, y tiene un `aria-label` que resume los datos.

## 4. Frontend: vista Rentabilidad (HU-2)

- [x] 4.1 Crear `features/rentabilidad/api.ts` y `consultas.ts` con `useTwr` y las funciones de formato en `es-ES` (F5). Verificar con tests unitarios del formato (`0.21` → "21,00 %", `0.11` → "+11,00 pp", negativo con `−`) y de la consulta (clave bajo `['cartera']`, `409` sin cartera).
- [x] 4.2 Crear `TablaRendimiento` con la fila Total (F4). Verificar con tests de Vitest:
  - `rentabilidad-twr::Rendimiento por posición con total en pantalla::Filas y total`: +200 USD sobre 1.000 y −100 USD sobre 2.000 → +100,00 USD y +3,33 %, calculado en céntimos enteros (también con 0,1 + 0,2 sin deriva);
  - `rentabilidad-twr::Rendimiento por posición con total en pantalla::Abiertas y cerradas`: ambas con su estado y sumadas;
  - `rentabilidad-twr::Rendimiento por posición con total en pantalla::Posición sin precio fuera del total`: `—` con el motivo, fuera del total y "1 posición sin precio no incluida en el total" (singular y plural);
  - `rentabilidad-twr::Rendimiento por posición con total en pantalla::Colores del total`: verde con `+`, rojo con `−`, cero sin color;
  - `rentabilidad-twr::Rendimiento por posición con total en pantalla::Sin cartera en la vista de rentabilidad`: mensaje que remite a la pestaña Cartera;
  - todas las posiciones sin precio → total `—`.
- [x] 4.3 Crear `PanelRentabilidad` con los indicadores, la comparación con el índice y la ayuda (F5). Verificar con tests de Vitest:
  - `rentabilidad-twr::Panel de rentabilidad en pantalla::Indicadores principales`: TWR acumulada y anualizada con dos decimales, fechas de inicio y fin y la ayuda;
  - `rentabilidad-twr::Panel de rentabilidad en pantalla::Anualizada no aplicable`: "No aplicable (periodo inferior a un año)";
  - `rentabilidad-twr::Panel de rentabilidad en pantalla::Comparación con el índice`: 21 % y 10 % → "SPY: 10,00 %" y "+11,00 pp" en verde, y en rojo con `−` si es negativa;
  - `rentabilidad-twr::Panel de rentabilidad en pantalla::Índice no disponible en pantalla`: "Índice de referencia no disponible" y la TWR de la cartera con normalidad.
- [x] 4.4 Crear `GraficoCurvas` (Recharts, línea) y `PeriodosTwr` (selector Mensual/Semanal, barras y tabla) (F5). Verificar con tests de Vitest:
  - `rentabilidad-twr::Panel de rentabilidad en pantalla::Curvas de la cartera y del índice`: las dos curvas con leyenda y trazo distinto, y la tabla incluye las columnas del índice y de la diferencia;
  - `rentabilidad-twr::Panel de rentabilidad en pantalla::Cambio de granularidad`: de Mensual a Semanal pasa de una fila por mes a una por semana ISO;
  - `rentabilidad-twr::Panel de rentabilidad en pantalla::Valores positivos, negativos y parciales`: barras en verde y en rojo, y la marca "parcial" en la tabla y en el gráfico; los `sin_inversion` sin barra;
  - `rentabilidad-twr::Panel de rentabilidad en pantalla::Actualización tras importar`: tras un `201` de importación se vuelve a pedir la TWR y el panel muestra los valores nuevos sin recargar.
- [x] 4.5 Crear `VistaRentabilidad` que compone el panel y la tabla, y conectarla en el mapa de vistas (F4, F5). Verificar con un test de Vitest de la vista entera con la API simulada y con la estrategia compartida disponible para futuras vistas.

## 5. Tests: E2E y trazabilidad (QA-01, HU-2, HU-3)

- [x] 5.1 Ampliar `frontend/e2e/` con las pestañas, la vista Estrategias y la vista Rentabilidad, contra nginx y la CSP reales, con la cartera de demo. Verificar tres ejecuciones seguidas en local:
  - recorrido por las cinco pestañas con clic y con `#/…` directo, y el botón Atrás;
  - Estrategias: elegir `cruce-medias` y volver a `rsi`, la tabla con las tres señales y, al pulsar `AAPL`, el gráfico con su lienzo visible y el aviso legal;
  - Rentabilidad: indicadores, curvas dibujadas, cambio Mensual/Semanal y la tabla con la fila Total (+2.343,10 USD sobre 3.925,63 USD de coste → +59,69 %; confirmar los valores con la cartera de demo antes de fijarlos);
  - ninguna violación de CSP (`securitypolicyviolation` y errores de consola) en ninguna vista;
  - los tests de FE-01 siguen pasando sin cambios.
- [x] 5.2 Quitar los bloques `[FE-02]` y `[FE-03]` de `backend/tests/escenarios_pendientes.toml`. Verificar que `uv run python tests/trazabilidad.py --vitest <json> --playwright <json>` pasa, con "Backtesting en pantalla" (FE-04) y las recomendaciones (FE-05) aún pendientes.

## 6. Documentación

- [x] 6.1 Actualizar el readme: sección 1.3 con las pestañas (bajo el aviso legal, una vista cada una, hash, teclado), la tabla de rentabilidad con total y las capturas nuevas en `docs/capturas/`; sección 2.6 con los tests de Vitest y E2E; sección 3.2 con la definición del Total; sección 6 con FE-02 y FE-03 hechos y las decisiones registradas para FE-05 (top 10 mezclando Compra y Venta y resumen del indicador); y la CSP en la sección 2.5 si procede. Verificar que el readme no contradice las specs `navegacion-dashboard`, `rentabilidad-twr` ni `estrategias-indicador`.

## Workflow follow-up

- Commit y push en `feature/entrega-2-sg` con el CI en verde, incluido el job `e2e`; después `/opsx:archive fe-03-estrategias`, que crea la spec `navegacion-dashboard` y sincroniza `rentabilidad-twr`.
- Siguiente ticket: FE-04 (sección de backtesting en pantalla), que sustituye el marcador de Backtesting.
