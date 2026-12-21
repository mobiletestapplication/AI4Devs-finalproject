> Detalla en esta sección los prompts principales utilizados durante la creación del proyecto, que justifiquen el uso de asistentes de código en todas las fases del ciclo de vida del desarrollo. Esperamos un máximo de 3 por sección, principalmente los de creación inicial o  los de corrección o adición de funcionalidades que consideres más relevantes.
Puedes añadir adicionalmente la conversación completa como link o archivo adjunto si así lo consideras


## Índice

1. [Descripción general del producto](#1-descripción-general-del-producto)
2. [Arquitectura del sistema](#2-arquitectura-del-sistema)
3. [Modelo de datos](#3-modelo-de-datos)
4. [Especificación de la API](#4-especificación-de-la-api)
5. [Historias de usuario](#5-historias-de-usuario)
6. [Tickets de trabajo](#6-tickets-de-trabajo)
7. [Pull requests](#7-pull-requests)
8. [Contexto avanzado](#8-contexto-avanzado)
9. [Criterio humano](#9-criterio-humano)

---

## 1. Descripción general del producto

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
En Plan Mode quiero explorar que criterios sugieres para un dashboard de trading de una cartera de inversion simulada. Me gustaria utilizar OpenSpec para importar la cartera, calcular rendimiento ponderado en el tiempo, sugerir una estrategia, hacer backtesting, y recomendar un numero limitado de operaciones de trading.
Que sugerencias de funcionalidades tienes? Razonala necesidad de las mismas.
No memorices nada.
 

**Prompt 2:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
/opsx:explore
 Vamos a documentar las specs de OpenSpec de un dashboard de trading moderno de una cartera de inversion simulada en un proyecto nuevo. No hay codigo que leer todavia.
 Antes de nada, sigue estas 4 premisas para las specs que se escriben en `openspec/specs/` con el formato exacto de una spec VIVA de OpenSpec:
  1. Un `## Purpose` de una o dos frases concisas y debajo `## Requirements` con `### Requirement:` en los que el sistema SHALL hacer algo, y bajo cada uno al menos un `#### Scenario:` de cuatro almohadillas con sus dos viñetas `- **WHEN**` y `- **THEN**`.
  2. En castellano, salvo las mayúsculas RFC-2119.
  3. NO uses secciones ADDED, MODIFIED ni REMOVED: eso es de un delta, y esto no es un delta, es la verdad actual del sistema.
  4. Describe solo comportamiento observable desde fuera. Nada de nombres de clase ni de rutas de archivo todavia. Para el backend, observable = la petición y la respuesta HTTP. Para el frontend, observable = lo que una persona ve y puede hacer en pantalla

 La primera feature tiene como entrada por el frontend un fichero XLSX que contiene las posiciones abiertas y cerradas, una vez cargado, el frontend muestra las acciones en la cartera en forma de tabla (Watchlist) asi como precio, rendimiento total, y si son Short o Long Capital Gains.
 La segunda feature que calcule el "Time-Weighted Rate of Return" (TWR) o "Tasa de Retorno Ponderada en el Tiempo" anualizada, mensual y semanal midiendo de manera precisa el rendimiento del inversor en las operaciones incluso si no se han cerrado aun (ya que son PNL).
 La tercera feature creara una estrategia de inversion basada en un indicador aplicada a las acciones que componen la cartera para ayudar con la toma de decisiones.
 La cuarta feature realizara backtesting de las operaciones realizadas en el pasado calculando rentabilidades y estrategias de mejora.
 La quinta feature mostrara 10 operaciones de trading recomendadas sobre los pnemonicos (tickers) que forman la cartera existente de acciones en base a la estrategia de trading seleccionada.
 Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda si no puedes definir claramente el requisito.


**Prompt 3:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
/opsx:propose resuelve las divergencias entre las specs y el fichero readme.md que edite a mano. Las specs son la fuente de verdad y he hecho una revision en plan mode con /ospx:explore antes de seguir adelante.

---

## 2. Arquitectura del Sistema

### **2.1. Diagrama de arquitectura:**

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
/opsx:explore Con las 5 specs vivas de `openspec/specs/` como fuente de verdad, propón la arquitectura de un MVP que va a desarrollar una sola persona. Compara un monolito modular con microservicios, separa la lógica financiera pura (posiciones, TWR, indicadores, backtest, recomendaciones) de los adaptadores (XLSX, proveedor de precios, base de datos y un LLM opcional) y dibuja un diagrama Mermaid `flowchart` con los componentes y sus tecnologías. Justifica el patrón elegido, sus beneficios y los sacrificios que implica.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda de arquitectura o diseño si no puedes definir claramente el requisito.

**Prompt 2:**
**Modelo:** Opus 5.5 xMedium
**Herramienta:** Claude Code
Compara yfinance, Stooq y Alpha Vantage como proveedor gratuito de precios diarios OHLC y de última cotización para el MVP. Diseña la abstracción que permita cambiar de proveedor sin tocar el dominio, la estrategia de caché en base de datos y qué debe responder la API cuando el proveedor no esté disponible.

### **2.2. Descripción de componentes principales:**

**Prompt 1:**
**Modelo:** Opus 5.5 xMedium
**Herramienta:** Claude Code
Genera la tabla de componentes principales (componente, tecnología, responsabilidad) coherente con el diagrama de la sección 2.1. Para los indicadores (RSI y ATR de Wilder, SMA), razona si conviene una implementación propia validada contra valores de referencia o una librería como pandas-ta o TA-Lib.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda de los componentes principales si no puedes definir claramente el requisito.

### **2.3. Descripción de alto nivel del proyecto y estructura de ficheros**

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
Propón la estructura de directorios del repositorio (backend FastAPI por capas api/application/domain/adapters/infrastructure, frontend React + Vite, `openspec/`) explicando el propósito de cada directorio. Añade una tabla de trazabilidad entre los artefactos de OpenSpec (proposal, specs, design, tasks) y las secciones del readme.md.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda del proyecto y su estructura de ficheros si no puedes definir claramente el requisito.

### **2.4. Infraestructura y despliegue**

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
Diseña la infraestructura del proyecto: `docker compose` con los servicios db, api y web; un pipeline de GitHub Actions con lint, tests, análisis de dependencias y de secretos; y un despliegue opcional en un PaaS gratuito. Incluye un diagrama Mermaid y explica el proceso de despliegue paso a paso.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda de infraestructura y despliegue si no puedes definir claramente el requisito.

### **2.5. Seguridad**

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
Actúa como revisor de seguridad con OWASP Top 10 2025 como referencia. El vector de ataque principal es la subida de un fichero XLSX. Enumera en una tabla riesgo → control las amenazas concretas (zip bomb, `.xlsm` con macros, XXE, inyección de fórmulas, path traversal, abuso de la API, secretos, dependencias vulnerables y prompt injection en la feature opcional con LLM) indicando el código HTTP con el que se rechaza cada caso.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda seguridad en la aplicacion o en su codigo si no puedes definir claramente el requisito.

### **2.6. Tests**

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
Traduce los escenarios WHEN/THEN de cada spec a una estrategia de tests: unitarios del dominio con casos calculados a mano (ST/LT en el aniversario de la compra y en años bisiestos, TWR neutral frente a aportaciones, ejecución del backtest sin sesgo de anticipación), integración API + PostgreSQL con Testcontainers y el proveedor de precios sustituido por un *fake*, E2E con Playwright del flujo principal y fixtures maliciosos para seguridad.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda en los test de los requisitos y de la  aplicacion si no puedes definir claramente la spec.

---

## 3. Modelo de Datos

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
A partir de las specs, diseña el modelo de datos mínimo en PostgreSQL y separa lo que se persiste de lo que se calcula bajo demanda. Dibuja un `erDiagram` de Mermaid con PK, FK, NOT NULL, CHECK e índices, garantizando una única cartera vigente. Documenta el formato del fichero XLSX de entrada y las fórmulas clave del dominio: rendimiento, clasificación ST/LT, rentabilidad diaria con aportaciones y retiradas, TWR anualizada según GIPS, intensidad de las señales y stop-loss/objetivo por ATR.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda del modelo de datos si no puedes definir claramente la spec.

**Prompt 2:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
Revisa el modelo de datos: tipos `NUMERIC` frente a `float` para importes, sustitución atómica de la cartera en una sola transacción y caché OHLC de precios diarios. Señala cualquier restricción que falte para que la base de datos rechace los mismos casos que las specs.

---

## 4. Especificación de la API

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
Lista los endpoints REST del MVP (base `/api`, cartera única sin identificador) asociados a cada feature y documenta en OpenAPI 3.0.3 los 3 principales: importación del XLSX, TWR y backtest. Los códigos de error comunes (400, 403, 404, 409, 413, 415, 422, 429, 500, 503) deben ser coherentes con los escenarios de las specs.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda de la API si no puedes definir claramente el requisito.

---

## 5. Historias de Usuario

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
Escribe una historia de usuario por feature con el formato Como / quiero / para, criterios de aceptación en Gherkin derivados de los escenarios de su spec y con ejemplos numéricos, prioridad MoSCoW y estimación en story points. Comprueba que cada historia cumple INVEST.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda de las historias de usuario si no puedes definir claramente el requisito.

---

## 6. Tickets de Trabajo

**Prompt 1:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
Genera 3 tickets de trabajo detallados para desarrollar de inicio a fin: uno de base de datos (esquema y migraciones con Alembic), uno de backend (endpoint de importación del XLSX con validación segura) y uno de frontend (carga del fichero y Watchlist). Cada uno con tipo, historia de usuario, estimación, dependencias, tareas, criterios de aceptación y Definition of Done. Añade un backlog resumido con el resto de tickets.
Al terminar, dime que features necesitan mas informacion y entrevistame para cualquier duda de los tickets de trabajo si no puedes definir claramente el requisito.


**Prompt 2:**
**Modelo:**  Opus 5.5 xMedium
**Herramienta:** Claude Code
/opsx:propose sec-01-seguridad-api sigue la spec y las recomendaciones de OWASP Top 10 2025, los datos de terceras partes como yfinance deben ser filtrados como entrada insegura. Considera que mas tarde, fe-01-carga-watchlist va a implementar una entrada del usuario que debe ser filtrada y validada. Ademas incluye SEC-01 a seguridad-api con escenarios de fallo observables (precio negativo, maximo < minimo, etc), filtrado de fichero por extension XLSX, o mayores de 5 MB.

Tras consultarme los cambios relevantes del ticket, continua con /opsx:apply sec-01-seguridad-api


**Prompt 3:**
**Modelo:**  Sonnet 5.5 xMedium
**Herramienta:** Claude Code
/opsx:propose fe-03-estrategias Ademas habilita las pestaña "Cartera" para la funcionalidad actual, y en las pestañas "Rentabilidad", "Estrategias, "Backtesting" y "Recomendaciones" utiliza diferentes vistas dentro de la misma pagina de en '@frontend/index.html' para poder visualizar como usuario final cada una de las vistas por separado y no en el mismo dashboard. Muestra estas 4 pestañas tras el etiqueta de cierre de elemento de parrafo HTML del "aviso-legal". Por ejemplo, lo siguiente va en la pestana "Rentabilidad": Para las posiciones cerradas y abiertas quiero ver el rendimiento por filas con una fila indicando el total de Rendimiento USD y Rendimiento %. 
En la pestaña "Recomendaciones" quiero una vista solo de las top 10 recomendaciones de Compra y Venta asi como un breve resumen del indicador tecnico que lo soporta.
Entrevistame para cualquier duda de las vistas en las pestañas antes de escribir codigo.


---

## 7. Pull Requests

**Prompt 1:**
**Modelo:** Opus 5.5 xMedium
**Herramienta:** Claude Code
 Para el PR de la Entrega 1 comprueba:
 * @readme.md y @propmpts.md incluyen ficha del proyecto, descripcion general (objetivo y funcionalidades), arquitectura (diagrama y componentes), modelo de datos, especificacion de la API, historias de usuario y tickets de trabajo (frontend, backend y base de datos), stack tecnologico y registro inicial de prompts.
 * Si no encuentras algo, preguntame antes de escribirlo ya que la entrega 1 no incluye codigo fuente, solo documentacion.
 Finalmente, si todo esta en verde, no hagas commit ya que quiero revisar minuciosamente antes de hacer un PR.

**Prompt 2:**
**Modelo:** Opus 5.5 xMedium
**Herramienta:** Claude Code
 Para la Entrega 2 comprueba:
 * Mi repositorio remoto en GitHub contiene los fichero Readme.md y Prompts.md actualizados (y lo que ya empuje en la Entrega 1).
 * El código incluye los scaffolds principales (Frontend, Backend y BD conectados o su equivalente).
 * El flujo principal está parcialmente operativo: al menos una funcionalidad funciona de extremo a extremo (ya hace algo real).
 * Describe 5 de las funcionalidades que he completado con el ciclo de OpenSpec ('/opsx:explore', 'propose' para planificacion y escribir la documentacion, 'apply' para escribir el codigo a partir de las specs y 'archive')
 * Comprueba que uso solo credenciales de prueba y no hay secretos en el repositorio (.env.example en su lugar).
 * La rama tiene la nomenclatura exacta: feature/entrega-2-sg.
 * Si mi repositorio es privado (Opción A), comprueba que ya le diste acceso de lectura a la cuenta de GitHub LIDR-AI4Devs
Finalmente, si todo esta en verde, procede con un commit y empuja los cambios al repo remoto con la nomenclatura mencionada para la entrega-2-sg y haz el PR.


**Prompt 3:**
**Modelo:** Opus 5.5 xHigh
**Herramienta:** Claude Code
 Para la Entrega 3 comprueba:
 * Existen tests unitarios que cuentan como suite basica sobre la logica clave de las funcionalidades;
 * existen tests de integracion sobre la conexion entre componentes (por ejemplo, OpenAPI y la base de datos);
 * existe al menos un test E2E que recorra el flujo principal de principio a fin;
 * existen los pasos de verificacion en el Readme.md.
 Ademas, revisa una vez mas que toda la documentacion y el codigo final esten en el repositorio, si no es asi, preguntame y usa el skill /commit para subirlo.
 Finalmente, si todo esta en verde, procede con un commit y empuja los cambios al repo remoto con la nomenclatura mencionada para la rama final-project-sg (no es necesario PR porque la rama ya contiene todo).
 

---

## 8. Contexto avanzado

Además de los prompts, el proyecto configura a Claude Code con piezas que se cargan solas en cada sesión: un `CLAUDE.md` con las reglas del repositorio, los skills de OpenSpec y de Impeccable, los subagentes de Impeccable y un hook. Se documentan en este orden: el hook (que une el skill de Impeccable con el flujo de las pull requests), el `CLAUDE.md`, los skills y comandos de OpenSpec, los subagentes de Impeccable y la demo en vídeo generada con Playwright y FFmpeg.

### 8.1. Hook `PreToolUse`: revisión del diseño del frontend antes de abrir una PR

**Prompt 1:**
**Modelo:** Sonnet 5.5
**Herramienta:** Claude Code
Acabo de editar localmente la seccion §7 "Pull Requests" del readme.md desde Visual Studio Code, solo inclui el segundo PR, haz un commit de ese fichero que he actualizado. Despues, crea un PreToolHook a modo de revisor de los PR si y solo si se toca el codigo del frontend para mantener el formato del proyecto con github/agents/impeccable-*.

**Qué se construyó** (commit `1004e9d`):

| Pieza | Fichero | Función |
|---|---|---|
| Registro del hook | `.claude/settings.json` | Evento `PreToolUse` con `matcher: "Bash"`: Claude Code ejecuta el script antes de cada orden de shell (10 s de límite). |
| Registro para Copilot | `.github/hooks/pr-review.json` | La misma regla para el agente de Copilot, que usa el formato de `.github/agents/`. |
| Script | `.github/hooks/revisor-pr-frontend.sh` | Decide si bloquear la orden. |
| Revisor | `.claude/agents/impeccable-finish-reviewer.md` (y su copia `.github/agents/impeccable-finish-reviewer.agent.md`) | Subagente del skill de Impeccable, de solo lectura: no puede escribir ni editar. |

**Cómo funciona.**
1. El hook solo actúa si la orden es de verdad `gh pr create`. Citarla en un mensaje de commit o en un `echo` no lo dispara.
2. Compara la rama con `main`. Si no hay ficheros en `frontend/`, deja pasar la PR sin más.
3. Si el frontend cambia, busca la marca `.git/pr-frontend-revisado`. Si contiene el SHA de `HEAD`, la revisión ya está hecha y deja pasar.
4. Si no, termina con código 2 y explica el motivo por stderr: la orden se bloquea y Claude recibe los pasos a seguir.

**Cómo entra el skill de Impeccable.** El mensaje de bloqueo obliga a pasar el subagente `impeccable-finish-reviewer`. Este revisa la interfaz terminada con ojos nuevos, fuera del hilo donde se construyó: recibe capturas de escritorio y móvil (`.impeccable/review/`), el contrato de diseño (`PRODUCT.md`, `DESIGN.md`, `.impeccable/design.json`) y devuelve una lista ordenada de correcciones materiales. El agente que programa las aplica y registra el commit revisado con `git rev-parse HEAD > .git/pr-frontend-revisado`.

**Criterio de diseño.** La marca guarda el SHA y no un simple "revisado": cualquier commit posterior la invalida y se vuelve a pedir la revisión. Así una PR no puede llevar cambios de interfaz que nadie haya mirado.

**Resultado real.** En el cierre de BE-06 y FE-05 (panel de Recomendaciones), el revisor dio primero `fix` con 8 puntos (barra de intensidad verde nativa, icono de aviso como glifo de texto, estado vacío engañoso, una petición por cada tecla, h1 distinto en móvil, entre otros). Se aplicaron todos y una segunda pasada dio `ship`. Después se registró la marca y la PR #3 se creó sin bloqueo.

### 8.2. `CLAUDE.md`: reglas del repositorio que se cargan en cada sesión

Fichero en la raíz del repositorio que Claude Code lee al empezar. Es corto a propósito: solo recoge lo que **no se deduce del código** y que, si faltara, haría que el asistente rompiera reglas del proyecto.

| Bloque | Qué fija | Para qué |
|---|---|---|
| Flujo OpenSpec | Las specs son la fuente de verdad; cada ticket es un change; el readme se actualiza tras `apply` y se comprueba antes de `archive`; castellano en todo | Evitar que el asistente invente requisitos o amplíe el MVP |
| Alcance del MVP | Una cartera, solo USD, sin dividendos ni cortos, importes en tipos decimales exactos (nunca `float`) | Restricciones que no se ven leyendo el código |
| Arquitectura | Monolito hexagonal, dominio puro, siete puertos y fronteras comprobadas en el CI | Que el dominio no importe frameworks ni I/O |
| Comandos y tests | Cómo ejecutar cada suite y que todo test cite su escenario `capability::Requirement::Scenario` | Que el asistente verifique su trabajo igual que el CI |
| Seguridad | Límites del XLSX, `defusedxml`, datos del proveedor como entrada no confiable | Regla de la spec `seguridad-api` |
| Ramas y revisión | Qué ramas no se tocan y cuándo se exige la revisión del frontend | Que no se modifique una entrega cerrada |

### 8.3. Skills y comandos de OpenSpec

El flujo spec-driven se invoca con comandos propios, definidos en `.claude/commands/opsx/` (`explore`, `propose`, `apply`, `archive`, `sync`, `update`). Cada uno tiene un skill gemelo en `.claude/skills/openspec-*`.

| Comando | Qué hace | Ejemplo real |
|---|---|---|
| `/opsx:explore` | Pensar y analizar sin escribir código | `/opsx:explore BE-06`: analizó los 31 escenarios y planteó el alcance |
| `/opsx:propose` | Crear el change con propuesta, specs, diseño y tareas; no toca el código | `/opsx:propose BE-06 y FE-05 en un solo change` |
| `/opsx:apply` | Implementar las tareas del change y marcarlas | `/opsx:apply be-06-fe-05-recomendaciones` (21 tareas) |
| `/opsx:archive` | Archivar el change terminado y aplicar sus deltas a las specs | Usado en los tickets de la Entrega 2 |

Su regla clave es la separación de permisos: `explore` y `propose` solo escriben artefactos de planificación y `apply` es el único que escribe código. Así el asistente no implementa nada que no se haya revisado antes.

El skill **Impeccable** (`.claude/skills/impeccable`) es el de diseño del frontend: fija el contrato visual (`PRODUCT.md`, `DESIGN.md`, `.impeccable/design.json`) que luego usa el revisor de 8.1.

### 8.4. Subagentes de Impeccable

Definidos en `.claude/agents/`. Un subagente trabaja en un contexto aparte y devuelve solo su informe, de modo que no contamina la conversación principal y revisa "con ojos nuevos".

| Subagente | Función | Herramientas |
|---|---|---|
| `impeccable-finish-reviewer` | Revisa una interfaz terminada contra el contrato de diseño y devuelve las correcciones materiales, con veredicto `ship` o `fix` | Todas menos `Write`, `Edit` y `NotebookEdit`: solo lee |
| `impeccable-documenter` | Registra `DESIGN.md` a partir de lo construido | Todas |
| `impeccable-asset-producer`, `impeccable-manual-edit-applier`, `impeccable-motion-reviewer` | Activos gráficos, ediciones manuales y revisión del movimiento | Según definición |

El revisor no puede editar a propósito: quien lo invoca aplica las correcciones y decide cuáles lo son. En este proyecto se usó dos veces sobre el panel de Recomendaciones (primero `fix`, después `ship`).

### 8.5. Demo en vídeo con Playwright y FFmpeg

**Prompt 1:**
**Modelo:** Sonnet 5.5
**Herramienta:** Claude Code
Crea una demo en video (2-3 min, 1080p, 30fps, H.264 MP4) del flujo real de **trAIde** para YouTube. El proyecto usa Playwright/Chromium para automatizar el UI real y FFmpeg para overlays, cursor, highlights, subtítulos inferiores y outro.

## Reglas estrictas
- Ejecuta contra la app real (levanta servidor si no está activo). No simules datos ni mockees pantallas.
- Resuelve rutas relativas desde la raíz del repo (`./datos-locales/cartera-ejemplo.xlsx`).
- Si un selector/texto exacto varía, usa locator resiliente y registra el fallback en log; no abortes por un label menor.
- Subtítulos abajo (barra semitransparente, legible, sincronizada con cada paso). Cursor visible con suavizado y pausas naturales.
- Salida final: `demo-traide.mp4` (y limpia temporales si quedan).

## Flujo (5 actos + outro)

1. **CARTERA** — Subtítulo: *"1. Cartera: importación XLSX, watchlist y ordenación"*
   - Ir a **Importar la cartera** -> subir `./datos-locales/cartera-ejemplo.xlsx` -> clic **Importar**.
   - Mostrar Watchlist con rectángulo rojo semitransparente (`rgba(255,0,0,0.22)`, borde rojo) sobre **Plusvalía**.
   - Clic **TICKER** (A-Z) -> radio **Abiertas** -> clic **Rendimiento %** (descendente).

2. **RENTABILIDAD** — Subtítulo: *"2. Rentabilidad: rendimiento %, TWR vs SPY y desglose"*
   - Destacar **Rendimiento %** en **Rendimiento por posición**.
   - Scroll a **TWR de la cartera** -> clic **¿Qué mide la TWR?** -> hover breve por la línea temporal de **Cartera Vs. SPY**.
   - Scroll a **TWR por periodo** -> hover 3 barras (izq->der) -> radio **Semana** (mismo barrido más lento) -> radio **Mensual** -> revisar con cursor tabla **PERIODO / TWR / SPY / DIFERENCIA** hasta el fondo.

3. **ESTRATEGIAS** — Subtítulo: *"3. Estrategias: cruce de medias y señales dinámicas"*
   - Seleccionar **Cruce de medias** -> scroll al final de la tabla.
   - Cambiar **MEDIA LARGA** `200` -> `100` -> enfocar cambios en **Señal** (Compra/Venta).

4. **BACKTESTING** — Subtítulo: *"4. Backtesting: comparativa, drawdown y métricas"*
   - Clic **Ejecutar backtest**.
   - **Comparativa** con **Ordenar por** = TWR (3s) -> cambiar a **Maximo drawdown** (3s).
   - Desplegar **¿Qué significa cada métrica?** -> scroll lento hasta el final.

5. **RECOMENDACIONES** — Subtítulo: *"5. Recomendaciones: gestión de riesgo y señales recientes"*
   - **RIESGO POR OPERACION (% DE LA CARTERA)** -> `2` -> scroll lento al final.
   - Subir -> marcar **Solo señales recientes**.

6. **Outro (4-5s)** — Fondo negro `#000`, texto blanco centrado exacto:
   ```text
   Master: AI4Devs 2026/08 @ Lidr
   Alumno: SG
   Proyecto: TrAIde
   Codigo escrito por LLMs: 99.999%
   ```

**Anotación sobre el prompt.** Se copia íntegro. El prompt original termina sin la valla de cierre (` ``` `) del bloque del outro, una errata de formato. Aquí se ha añadido solo esa línea para que el Markdown se renderice bien; el texto no cambia. No afectó al resultado: el outro salió con el texto exacto, incluido «Proyecto: TrAIde».

**Qué se construyó.** El vídeo `demo-traide.mp4` (2:54, 1080p, 30 fps, H.264, sin audio). No se sube a git: vive en `datos-locales/sample/`, que `.gitignore` excluye.

| Pieza | Función |
|---|---|
| Guion de Playwright (Chromium) | Recorre la app real durante los 5 actos: importa `./datos-locales/cartera-ejemplo.xlsx` y usa precios reales de yfinance. No hay datos simulados |
| Capa visual en la página | Cursor suavizado, ondas al hacer clic, rectángulos rojos `rgba(255,0,0,.22)` y barra de subtítulos inferior, inyectados como elementos del DOM para que vayan sincronizados con cada paso |
| Captura | Screencast de Chromium por CDP, en lugar del `recordVideo` de Playwright, que sale a ~1 Mbps y deja borroso el texto a 1080p |
| FFmpeg | Codifica en H.264, concatena los actos y genera el outro de 5 s en negro con el texto exacto |
| Calentamiento y limpieza | Un pase previo sin grabar llena la caché de precios; al terminar se borran los fotogramas temporales (~600 MB) y la cartera de la base de desarrollo |

**Reglas del prompt que condicionan el diseño.** «Ejecuta contra la app real» descarta los mocks, y «locator resiliente y registra el fallback» hace que un texto distinto no aborte la grabación. Cada fallback queda en el log de la ejecución.

---

## 9. Criterio humano

Casos en los que la propuesta del asistente se corrigió, se limitó o se rechazó por una decisión propia, con el motivo.

### 9.1. Limitar el alcance: implementar la spec tal cual

**Prompt 1:**
**Modelo:** Sonnet 5.5
**Herramienta:** Claude Code
/opsx:explore BE-06 aborda los 31 escenarios pendientes para establecer un rate de Recomendacion de Compra/Venta/Mantener por cada stock.

**Qué propuso la IA:** tras leer la spec, advirtió que "Mantener" no existe en ella (solo hay Comprar y Vender) y ofreció ampliar el alcance con una lista de Mantener.
**Criterio humano:** respondí "Opción 1, un solo change": implementar la spec tal cual, sin ampliar el MVP, porque `CLAUDE.md` prohíbe ampliar el alcance sin un change explícito.
**Corrección posterior:** exigí llevar a la spec el caso del ATR en cero, que solo cubría un test, para que la spec siga siendo la fuente de verdad.

### 9.2. No abortar por un detalle menor: el fallback queda registrado

**Qué ocurrió:** el prompt del vídeo (8.5) pedía pulsar el radio **Semana**, pero la interfaz lo llama **Semanal**.
**Qué hizo la IA:** el localizador de rol buscaba `semana` sin distinguir mayúsculas, lo encontró igualmente y dejó en el log «el radio se llama «Semanal» en la interfaz (la guía decía «Semana»)».
**Criterio humano:** había escrito en el prompt «usa locator resiliente y registra el fallback; no abortes por un label menor». Evita rehacer una grabación de casi 3 minutos por una palabra, pero sin ocultar la diferencia: el log la deja a la vista y se revisa al final. Un fallo grave, como un dato o un flujo distinto del esperado, sí debe parar la grabación.
