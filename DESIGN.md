---
name: trAIde
description: Análisis de cartera en local con el aire de las páginas salmón de la prensa económica.
colors:
  papel: "#f4dccb"
  papel-hondo: "#ecccb7"
  papel-claro: "#f9ebe1"
  tinta: "#1f1a17"
  tinta-suave: "#5c4638"
  filete: "#a8876f"
  filete-fino: "#cfac95"
  baja: "#9c2a1d"
  sube: "#1d6b3a"
  serie-estrategia: "#1f4e79"
  serie-estrategia-2: "#6b3a7d"
  serie-indice: "#7a5200"
typography:
  display:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "4.5rem"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "-0.03em"
  headline:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "2.25rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "-0.01em"
  brand:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "2rem"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "-0.01em"
  headline-result:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "1.75rem"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "1.375rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  lead:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.45
  body:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  data:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  label-button:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1
  caption:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
  label-nav:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0.08em"
  label-column:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.5
    letterSpacing: "0.08em"
rounded:
  boton: "2px"
spacing:
  paso: "8px"
  paso-1-5: "12px"
  paso-2: "16px"
  paso-2-5: "20px"
  paso-3: "24px"
  paso-4: "32px"
  paso-5: "40px"
  paso-6: "48px"
  paso-8: "64px"
components:
  button-secundario:
    backgroundColor: "{colors.papel-claro}"
    textColor: "{colors.tinta}"
    typography: "{typography.label-button}"
    rounded: "{rounded.boton}"
    padding: "0 20px"
    height: "44px"
  button-secundario-hover:
    backgroundColor: "{colors.papel-hondo}"
  button-principal:
    backgroundColor: "{colors.tinta}"
    textColor: "{colors.papel-claro}"
    typography: "{typography.label-button}"
    rounded: "{rounded.boton}"
    padding: "0 20px"
    height: "44px"
  button-principal-hover:
    backgroundColor: "#3a302a"
  button-disabled:
    backgroundColor: "transparent"
    textColor: "{colors.tinta-suave}"
  nav-seccion:
    textColor: "{colors.tinta-suave}"
    typography: "{typography.label-nav}"
  nav-seccion-actual:
    textColor: "{colors.tinta}"
  tabla-cabecera:
    textColor: "{colors.tinta-suave}"
    typography: "{typography.label-column}"
    padding: "8px 12px 8px 0"
  tabla-celda:
    textColor: "{colors.tinta}"
    typography: "{typography.data}"
    padding: "10px 12px 10px 0"
  aviso-error:
    textColor: "{colors.baja}"
  aviso-legal:
    textColor: "{colors.tinta-suave}"
    padding: "8px 0"
---

# Design System: trAIde

## Overview

**Creative North Star: "La página de cotizaciones del día"**

trAIde se lee como el cuaderno salmón de un diario económico: papel tintado, tinta casi negra, titulares serif y columnas de datos separadas por filetes. La cartera de una persona se trata como una página de mercado, no como un panel de software: el resultado se anuncia con una cifra titular y los fallos se listan como una tabla de cotizaciones, por fila y columna. El mundo se eligió en la ronda de decisión como «Páginas salmón» (prensa económica).

La densidad es la de un periódico: poco adorno, mucho dato, jerarquía por tipografía y filetes en lugar de cajas, sombras o color. El único color con intención es el rojo de cotización a la baja, y está reservado a los errores. Todo es plano y cuadrado; la profundidad la ponen las líneas.

El sistema vive bajo una CSP estricta de nginx (`style-src 'self'`, `font-src 'self'`): solo CSS empaquetado por Vite, ningún estilo en línea, fuentes autoalojadas y ningún recurso de otro origen. El modo es solo claro (`color-scheme: light`); el papel salmón es la identidad.

**Key Characteristics:**
- Fondo de papel salmón y tinta casi negra; sin blanco puro.
- Serif de periódico solo en marca, títulos, entradilla y cifra titular; todo lo demás en sans del sistema con cifras tabulares.
- Separación por filetes (doble bajo la cabecera, finos entre columnas y filas), nunca por tarjetas o sombras.
- Rojo solo para errores, siempre con texto e icono.
- Esquinas casi rectas (2px) solo en botones.

## Colors

Una paleta de papel y tinta con un único acento funcional: el rojo de la baja.

### Primary
- **Tinta de imprenta** (tinta): texto principal, títulos, filetes fuertes (bajo títulos, bajo la cabecera de tabla y el doble filete de la cabecera), fondo del botón principal, anillo de foco y fondo de la selección de texto.

### Secondary
- **Rojo a la baja** (baja): exclusivo de errores: el aviso de error y la columna «Motivo» de la tabla de errores. Contraste 5,77:1 sobre papel.

### Neutral
- **Papel salmón** (papel): fondo de toda la página (`html` y `body`).
- **Papel hondo** (papel-hondo): estado hover del botón secundario; el papel «apretado».
- **Papel claro** (papel-claro): la superficie más clara del sistema; fondo del botón secundario y texto del botón principal. Nunca fondo de sección.
- **Tinta suave** (tinta-suave): texto secundario: navegación no activa, aviso legal, entradilla, pies, notas, `caption` y cabeceras de tabla, texto deshabilitado. Contraste 6,68:1 sobre papel.
- **Filete** (filete): filete de 1px bajo el aviso legal, filete vertical entre las dos columnas y borde de controles deshabilitados. Solo líneas, nunca texto (2,51:1).
- **Filete fino** (filete-fino): separación entre filas de tabla y sobre la zona de resultado.

### Named Rules
**La regla del rojo a la baja.** `baja` solo marca errores (mensaje de rechazo, motivo de fila, comprobación local del fichero) y, desde la Watchlist, el rendimiento negativo; `sube` (verde) marca solo el rendimiento positivo. Nunca para decorar, enlazar ni enfatizar, y nunca como única señal: siempre acompaña a un texto explícito (el signo `+` o `−` en los rendimientos) y, en los avisos, al icono de triángulo.

**La regla del papel sin blanco.** No hay `#fff` en el sistema. La superficie más clara es `papel-claro` y solo vive en controles; las secciones se asientan directamente sobre el papel.

## Typography

**Display Font:** Source Serif 4, autoalojada en `frontend/src/shared/ui/fuentes/` (600–700 redonda e Italic 400, subconjuntos latin y latin-ext en woff2), con Georgia y Times New Roman de respaldo.
**Body Font:** sans del sistema (`system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif`).

**Character:** un titular de periódico con cuerpo y contraste sobre una sans neutra y legible que trata cada cifra como dato. El contrato de dirección pedía Georgia del sistema; el build autoaloja Source Serif 4 (permitido por `font-src 'self'`) y deja Georgia como respaldo. Manda el build.

### Hierarchy
- **Display** (serif 700, 4.5rem, 1, -0.03em): la cifra titular del resultado; el número de posiciones importadas.
- **Headline** (serif 700, 2.25rem, 1.1): título de la pantalla (`h1`), con `text-wrap: balance`.
- **Brand** (serif 700, 2rem, 1): la marca «trAIde» en la cabecera.
- **Headline-result** (serif 700, 1.75rem, 1.15): la etiqueta bajo la cifra titular («posiciones importadas»).
- **Title** (serif 700, 1.375rem, 1.2): títulos de columna (`h2`), con filete de tinta de 1px debajo.
- **Lead** (serif Italic 400, 1.125rem, 1.45, máx. 46ch): la entradilla bajo el título, en `tinta-suave`.
- **Body** (sans 400, 1rem, 1.5, `tabular-nums`): texto base de toda la página.
- **Data** (sans 400, 0.9375rem): celdas de tabla y línea del fichero elegido.
- **Label-button** (sans 600, 0.9375rem, 1): texto de botones.
- **Caption** (sans 400, 0.875rem): `caption` de tablas.
- **Label-nav** (sans 400, 0.8125rem, 0.08em, MAYÚSCULAS): secciones de la cabecera; la actual en 700. El aviso legal usa el mismo cuerpo sin mayúsculas.
- **Label-column** (sans 600, 0.75rem, 0.08em, MAYÚSCULAS): cabeceras de columna de tabla.

### Named Rules
**La regla de la tinta serif.** La serif solo aparece en marca, títulos, entradilla y cifra titular. Datos, controles, tablas, avisos y navegación van en la sans del sistema con cifras tabulares (`font-variant-numeric: tabular-nums` en `body`). La serif redonda solo existe en 600–700 y la cursiva solo en 400: no se usa serif redonda por debajo de 600.

**La regla de la cifra titular.** El resultado de una operación se anuncia con un número en Display sobre su etiqueta en Headline-result, seguido de un pie en `tinta-suave`. Una cifra titular por pantalla.

**La regla de la cabecera de columna.** Las mayúsculas espaciadas (0.08em) son exclusivas de las pestañas y de las cabeceras de tabla, como en una página de cotizaciones. No se usan como antetítulo ni etiqueta sobre títulos.

## Layout

Contenedor centrado de 1280px de ancho máximo con márgenes laterales de 48px (16px por debajo de 720px). El ritmo se construye sobre un paso de 8px (`--paso`) y sus múltiplos: 12, 16, 20, 24, 32, 40, 48 y 64px.

La página apila cabecera, aviso legal y contenido. La cabecera alinea la marca y las secciones por la base, separadas por 24px, sobre el doble filete; bajo 720px pasa a columna con la marca arriba. El contenido arranca 32px bajo el aviso y deja 64px al pie.

La pantalla se compone en dos columnas de periódico (5fr : 6fr): a la izquierda la acción (título, entradilla, controles, resultado) y a la derecha la tabla de referencia o de errores, separadas por un filete vertical con 40px de calle a cada lado. Bajo 900px las columnas se apilan y el filete vertical se convierte en un doble filete de tinta horizontal con 40px encima y 24px de aire.

**La regla de la columna de diario.** Las zonas se separan con calles y filetes, no con contenedores: ninguna sección lleva fondo, borde perimetral ni radio.

## Elevation & Depth

Sistema completamente plano: no hay sombras ni capas tonales. La profundidad y la jerarquía se expresan con filetes de distinto peso y con el contraste tinta/papel.

### Named Rules
**La regla del filete.** Cada separación tiene su peso: doble filete de tinta de 3px bajo la cabecera (y entre columnas apiladas en móvil); 1px de tinta bajo los títulos de columna y bajo la cabecera de tabla; 1px de `filete` entre columnas y bajo el aviso legal; 1px de `filete-fino` entre filas y sobre el resultado. Nunca `box-shadow`.

## Shapes

Geometría de imprenta: todo es rectangular. El único radio es el de los botones (2px), apenas un canto suavizado. Tablas, columnas y avisos no tienen radio ni borde perimetral. Los iconos son SVG en línea de 16px de caja (18px en el aviso de error), trazo de 1.5 en `currentColor`, sin relleno.

## Components

### Buttons
Sobrios y tipográficos, como un botón de formulario de imprenta.
- **Shape:** canto casi recto (2px), alto mínimo de 44px, 20px de relleno lateral, borde de 1px en tinta, icono opcional de 16px a 8px del texto.
- **Principal:** fondo tinta con texto papel claro («Importar»); hover a una tinta algo más clara (#3a302a).
- **Secundario:** fondo papel claro con texto y borde de tinta («Seleccionar fichero»); hover a papel hondo.
- **Hover / Focus:** transición de fondo y color de 160ms `ease-out`, anulada con `prefers-reduced-motion`. El foco es un contorno de 2px de tinta separado 3px.
- **Disabled:** fondo transparente, borde `filete`, texto `tinta-suave`, cursor `not-allowed`.

### Inputs / Fields
- **Selector de fichero:** el `input type="file"` queda oculto para la vista pero accesible (clase de solo lector) y su `label` adopta el botón secundario; el foco del input se dibuja sobre la etiqueta. Debajo, una línea en Data con el nombre del fichero en 600 y su tamaño, o una nota en `tinta-suave` si no hay fichero.

### Navigation
- **Pestañas (fe-03-estrategias):** cinco pestañas en Label-nav (mayúsculas, 0.08em) **bajo el aviso legal**, en `tinta-suave`, sobre un filete doble; cada una es un `<button role="tab">`. La activa (`aria-selected="true"`) pasa a tinta, 700 y un filete de 3px de tinta debajo, de modo que se distingue sin color. Sin cajas ni sombras; el foco es el contorno de 2px de siempre. En pantallas estrechas la lista se desplaza en horizontal dentro de su contenedor, sin salto de línea. La cabecera conserva solo la marca.

### Aviso legal
Una línea en 0.8125rem y `tinta-suave` bajo la cabecera, con filete de 1px debajo y `role="note"`. Siempre visible en todas las pantallas.

### Tabla de cotizaciones
La firma del sistema: tablas a todo el ancho de su columna, sin bordes verticales ni fondo. `caption` en Caption y `tinta-suave`; cabeceras en Label-column sobre filete de tinta; celdas en Data con 10px de alto de relleno y filete fino entre filas, alineadas arriba. La columna «Fila» va en 700, alineada a la derecha y sin corte, para localizar el error en el Excel; en la tabla de errores, la columna «Motivo» va en `baja`.

### Aviso de error
Texto en `baja` y 600 con el icono de triángulo de 18px a su izquierda. Se usa para la comprobación local del fichero (con `role="alert"`) y para el rechazo de la API dentro de la región `aria-live` del resultado.

### Cifra titular
El resultado correcto: número en Display, etiqueta en Headline-result y pie en Body `tinta-suave` con el desglose. Vive en la región de resultado, separada 40px de los controles por un filete fino; vacía, la región no ocupa espacio.

## Do's and Don'ts

### Do:
- **Do** asentar cada pantalla sobre el papel salmón (`papel`) con texto en `tinta`, y reservar `papel-claro` para controles.
- **Do** separar zonas con la jerarquía de filetes (doble de 3px, 1px de tinta, 1px de `filete`, 1px de `filete-fino`) y calles en múltiplos de 8px.
- **Do** escribir datos, controles y tablas en la sans del sistema con cifras tabulares, y la serif solo en marca, títulos, entradilla y cifra titular.
- **Do** acompañar cada error de texto explícito y del icono de triángulo; el estado nunca se comunica solo con color.
- **Do** pintar todo el contenido que llega de la API o del fichero como texto de React, nunca como HTML.
- **Do** poner los estilos en ficheros CSS empaquetados por Vite y las fuentes autoalojadas en `frontend/src/shared/ui/fuentes/`, para cumplir `style-src 'self'` y `font-src 'self'`.
- **Do** dibujar los iconos como SVG en línea de trazo 1.5 en `currentColor` y `aria-hidden`.
- **Do** mantener el aviso legal visible bajo la cabecera en todas las pantallas.

### Don't:
- **Don't** usar `baja` (el rojo) para nada que no sea un error o un rendimiento negativo, ni `sube` (el verde) para nada que no sea un rendimiento positivo.
- **Don't** usar estilos en línea (`style=`), fuentes, scripts ni imágenes de otro origen.
- **Don't** usar la serif en datos, tablas, botones o avisos, ni en redonda por debajo de 600.
- **Don't** introducir tarjetas, sombras, fondos de sección, radios mayores de 2px ni blanco puro.
- **Don't** usar mayúsculas espaciadas como antetítulo o etiqueta sobre un título; quedan para la navegación y las cabeceras de tabla.
- **Don't** usar `filete` o `filete-fino` como color de texto.
