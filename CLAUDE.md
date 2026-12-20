# CLAUDE.md

Guía para Claude Code en este repositorio. El contexto detallado del proyecto está en
`openspec/config.yaml` y en `readme.md`; aquí solo va lo imprescindible para trabajar.

## Proyecto

**trAIde**: dashboard web educativo. Importa una cartera simulada desde un XLSX y ofrece
Watchlist ST/LT, TWR, estrategias por indicador, backtesting y hasta 10 operaciones
recomendadas. Nunca ejecuta órdenes reales y siempre muestra que no es asesoramiento
financiero.

## Flujo de trabajo: OpenSpec (spec-driven)

- Fuente de verdad: `openspec/specs/` (specs vivas). El `readme.md` se deriva de ellas;
  si divergen, **prevalecen las specs**.
- Cada ticket es un change de OpenSpec (`openspec/changes/`; los terminados, en `archive/`).
  Comandos: `/opsx:propose`, `/opsx:apply`, `/opsx:archive`, `/opsx:explore`, `/opsx:sync`.
- Tras `apply`, actualiza las secciones afectadas del readme (tabla de trazabilidad, §2.3).
  Antes de `archive`, comprueba que el readme no contradice las specs.
- No ampliar el alcance del MVP sin un change explícito.
- Idioma: artefactos, commits y documentación en **castellano**; solo SHALL/MUST/SHOULD/MAY
  en inglés y en mayúsculas.

## Alcance del MVP (restricciones no deducibles del código)

- Una única cartera, sin autenticación; cada importación válida sustituye a la anterior.
- Solo USD. Sin divisas, dividendos, splits, comisiones, deslizamiento, efectivo ni cortos.
- Una fila del XLSX = una posición (sin FIFO de ventas a lotes).
- Importes y cantidades con tipos decimales exactos, **nunca float**.
- Precios diarios OHLC de yfinance (`auto_adjust=False`), cacheados en BD.

## Arquitectura

Monolito modular hexagonal. Dominio puro sin I/O; siete puertos: LectorCartera,
ProveedorPrecios, RepositorioCartera, CachePrecios, Reloj, ClienteLLM, IndicadoresTecnicos.

- `backend/app/`: `domain` (puro) ← `application` ← `api`; `adapters` (indicadores, llm,
  precios, reloj, xlsx) e `infrastructure` (config, db). `scripts/` contiene seed, demo y OpenAPI.
- `frontend/src/`: `app`, `shared`, y `features/` (cartera, rentabilidad, estrategias,
  backtesting, recomendaciones).
- Las fronteras se comprueban en CI: import-linter (backend) y ESLint
  `import/no-restricted-paths` (frontend). **No las rompas**; el dominio no importa
  fastapi, sqlalchemy, pandas, yfinance, etc.

## Comandos

Backend (`cd backend`, gestor `uv`):
- `uv sync --frozen` · instalar dependencias
- `uv run pytest` · tests (excluye `-m red`, que llama al proveedor real)
- `uv run ruff check . && uv run ruff format --check .` · lint y formato
- `uv run mypy` · tipos estrictos
- `uv run lint-imports` · fronteras de arquitectura
- `uv run python tests/trazabilidad.py --vitest <json> --playwright <json>` · trazabilidad (QA-01)

Frontend (`cd frontend`):
- `npm ci` · `npm run dev` · `npm run build` · `npm run lint` · `npm run typecheck`
- `npm test` (Vitest) · `npm run e2e` (Playwright)
- `npm run tipos` · regenera `esquema.ts` desde `openapi.json`; no editar a mano

Docker (raíz): `docker compose up` (dev, con override) ·
`docker compose -f compose.yaml up -d --build` (demo). Requiere `POSTGRES_PASSWORD` en `.env`.

## Convenciones de tests

- Todo test cita su escenario `capability::Requirement::Scenario`:
  - pytest: `@pytest.mark.escenario("…")`
  - Vitest / Playwright: el título del test empieza por el identificador.
- El CI falla si un escenario de spec no tiene test; los pendientes van en
  `backend/tests/escenarios_pendientes.toml` con su ticket.
- Cada tarea de código cumple la Definition of Done del readme (§6).

## Seguridad (spec `seguridad-api`)

- XLSX no confiable: máx. 5 MB, validación del ZIP sin descomprimir (límites de entradas,
  50 MB descomprimidos y proporción de compresión), XML solo con `defusedxml`.
- La API valida host y origen, limita la frecuencia de las operaciones caras (429),
  devuelve 400 sin eco del valor y errores sin detalles internos (`application/problem+json`).
- Los datos del proveedor de mercado son entrada no confiable.
- Contenedores endurecidos (`cap_drop: ALL`, `no-new-privileges`). `.env` está ignorado;
  el CI ejecuta gitleaks.

## Ramas

- `feature/entrega-1-sg`: Entrega 1 cerrada; **no modificar**.
- `feature/entrega-2-sg`: Entrega 2 (OPS-01, DB-01, SEC-01, BE-01a/01b/02/03/04/05/07, FE-01/03/04).
- `final-project-sg`: entrega final (Entrega 3); es la rama de trabajo actual y contiene todo.
  El CI solo se dispara en `main`, `feature/**` y PRs a `main`: para verlo en verde se sube
  también a `feature/final-project-sg` (PR #3).

## Revisión del frontend antes de una PR

Un hook `PreToolUse` (`.github/hooks/revisor-pr-frontend.sh`) bloquea `gh pr create` si la
rama toca `frontend/` sin revisión. Pasa el subagente `impeccable-finish-reviewer`, aplica
sus correcciones materiales y registra `git rev-parse HEAD > .git/pr-frontend-revisado`.
Cualquier commit posterior invalida la marca.
