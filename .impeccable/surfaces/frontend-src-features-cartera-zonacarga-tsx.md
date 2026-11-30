---
version: 1
slug: "frontend-src-features-cartera-zonacarga-tsx"
primary_target: "frontend/src/features/cartera/ZonaCarga.tsx"
related_targets: ["frontend/src/app/App.tsx", "frontend/src/app/Pestanas.tsx"]
---

# Formulario de subida de la cartera

## Scope

Modo: Operate. Formulario mínimo de importación del XLSX de la feature Cartera (be-01b-importacion): selección con el explorador, nombre del fichero, comprobación en pantalla (.xlsx, 5 MB), envío y resultado (201, 422, 413, 415, 429, otros). Desde fe-01-watchlist incluye arrastrar y soltar, confirmación de sustitución (dialog nativo) y la Watchlist (WatchlistTable.tsx), con verde para el rendimiento positivo y rojo para el negativo, siempre con signo.

## Audience and task

Inversor particular o estudiante que importa su Excel en local, en escritorio. Tarea: elegir el fichero, importarlo y entender en segundos si entró o qué fila y columna fallan. Restricciones: CSP `style-src 'self'` y `font-src 'self'` (solo CSS empaquetado, fuentes del sistema, sin estilos en línea), aviso legal siempre visible, castellano, voz técnica y concisa.

## Direction contract

THESIS: La cartera se lee como la página de cotizaciones del día; rechaza la tarjeta blanca con zona de arrastre del sector.
OWN-WORLD: Fondo papel salmón, tinta casi negra, rojo de cotización a la baja solo para errores; titulares serif de periódico (Georgia del sistema), datos y controles en sans del sistema con cifras tabulares; doble filete bajo la cabecera y filetes finos entre columnas.
STORY: La persona elige su Excel, lo importa y ve una cifra titular con sus posiciones o la tabla de motivos por fila y columna, sin dudar de qué hacer después.
FIRST VIEWPORT: Cabecera con «trAIde» en serif y las secciones a la derecha sobre doble filete; aviso legal en una línea; dos columnas separadas por filete: a la izquierda título, controles «Seleccionar fichero»/«Importar» y la cifra titular; a la derecha la tabla de errores como tabla de cotizaciones.
FORM: Páginas salmón de la prensa económica, candidato 1 de mi lista ordenada (elegido por el usuario como IMPECCABLE’S PICK); seed:e98ee4337fac23c0. Movimiento distintivo: el resultado como cifra titular y la tabla de errores en el ritmo de columnas de una página de cotizaciones.
RAISES: estado nunca solo por color (texto y forma); códigos de fila y columna para localizar el error en el Excel; cifras tabulares en columnas fijas.

## Unresolved

- Identidad completa de los demás paneles (Rentabilidad, Estrategias, Backtesting, Recomendaciones) al llegar sus tickets.
