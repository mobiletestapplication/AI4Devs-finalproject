# Proposal: be-06-fe-05-recomendaciones

## Why

La pestaña Recomendaciones sigue mostrando "Esta sección estará disponible próximamente". Las señales (BE-04) dicen qué emite cada estrategia por ticker, pero no cuáles merecen actuar primero ni con qué niveles. Este change cierra la feature F5 (HU-5): hasta 10 operaciones Comprar/Vender sobre los tickers con posición abierta, ordenadas por intensidad, con stop-loss, objetivo, cantidad por riesgo, antigüedad de la señal y avisos fiscal y de wash sale. Es lo último que falta de las cinco funcionalidades principales para la entrega de la Lección 3.

Cubre los **tickets BE-06 y FE-05** (5 SP + 5 SP, backlog de la sección 6 del readme), feature **F5** e historia **HU-5**. Van en un solo change por decisión del usuario: backend primero y frontend después, sin dejar la API sin pantalla.

## What Changes

- **Dominio puro** (`Decimal`, sin I/O): selección de candidatas (Compra/Venta, una por ticker, orden por intensidad y ticker, 10 primeras), filtro por antigüedad antes del límite, stop-loss y objetivo por ATR(14), cantidad sugerida por riesgo con capital y peso, aviso fiscal en ventas y aviso de wash sale en compras.
- **Caso de uso** que reutiliza `evaluar_serie` y `desde_cuando` de BE-04 y el puerto `IndicadoresTecnicos.atr`, y valora la cartera al último cierre.
- **`GET /api/recomendaciones`** con `estrategia`, parámetros de la estrategia, `riesgo` (0,1-5, defecto 1) y `antiguedad_max` (0-250): `200`, `400`, `404`, `409` y `503` según la sección 4 del readme. OpenAPI regenerado y tipos del frontend en el mismo commit.
- **Panel Recomendaciones** en la pestaña que hoy es `VistaPendiente`: lista numerada con etiqueta Comprar/Vender, barra de intensidad, motivo, antigüedad con "Nueva", niveles y cantidad en las compras, campo de riesgo con validación, filtro "Solo señales recientes", iconos de aviso, fecha de la sesión y aviso legal. Usa la estrategia compartida de la sesión.
- **Quitar los bloques `[BE-06]` y `[FE-05]`** de `backend/tests/escenarios_pendientes.toml` y actualizar el readme (estado de la pestaña, trazabilidad, DoD).

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `operaciones-recomendadas`: el requisito "Selección de las operaciones recomendadas" excluye también las Compra con ATR(14) igual a cero (precio plano), con un escenario nuevo. Es un caso límite que apareció al implementar y que la spec no recogía. El resto de sus requisitos (12 en total, 41 escenarios con este) ya estaban en la spec y este change los implementa sin cambiarlos.
- `navegacion-dashboard`: se retira el requisito "Vista pendiente de Recomendaciones" (REMOVED), que solo valía mientras la pestaña no estuviera construida, como se hizo con Backtesting en FE-04.

## Fuera de alcance

- **Una lista de Mantener o un rating por cada stock:** la spec excluye Mantener y "Sin datos suficientes" a propósito; ampliar el alcance exige un change explícito. El mensaje de "menos de 10 operaciones" lo explica.
- **S1, justificación en lenguaje natural con LLM:** el puerto `ClienteLLM` sigue sin adaptador; el motivo es el texto determinista de la spec.
- **Recomendar tickers que no están en la cartera**, órdenes reales, comisiones, divisas, splits y dividendos (MVP).
- **Persistir recomendaciones o cachearlas:** se calculan bajo demanda, como las señales.
- **Resumen de cartera (BE-08), cabecera y descarga de ejemplo (FE-06) y REL-01:** siguen en la Entrega 3 como changes aparte.
- **Reglas fiscales reales:** el aviso de wash sale y el fiscal son informativos y educativos.

## Impact

- **Backend:** `app/domain/recomendaciones.py` (nuevo) y sus modelos en `modelos.py`; `app/application/recomendar_operaciones.py`; `app/api/routers/recomendaciones.py` registrado en la app; `dependencias.py` si hace falta. Sin cambios de esquema, dependencias ni Docker.
- **Contrato:** el OpenAPI gana `GET /api/recomendaciones`; `npm run tipos` regenera `esquema.ts` en el mismo commit.
- **Frontend:** `src/features/recomendaciones/` (nueva) y el mapa de vistas de `App.tsx`, que deja de usar `VistaPendiente` para esta pestaña. Reutiliza `shared/estrategia`; no importa otras features (frontera ESLint).
- **Tests:** unitarios de dominio con los ejemplos numéricos de la spec, caso de uso, integración HTTP, Vitest del panel y un E2E de Playwright sobre la pila `traide-e2e`.
- **Trazabilidad:** 40 escenarios pasan de pendientes a cubiertos, se añade 1 nuevo con su test y se retira 1 (la vista pendiente); de 228/286 a 268/286, con 18 pendientes (BE-08 y FE-06).
