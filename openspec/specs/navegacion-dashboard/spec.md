# navegacion-dashboard Specification

## Purpose
Organizar el dashboard en vistas independientes, una por sección, dentro de la misma página y bajo el aviso legal, para que la persona vea cada sección por separado y pueda moverse entre ellas con ratón, teclado o enlace directo.

## Requirements

### Requirement: Pestañas del dashboard
El sistema SHALL mostrar justo debajo del aviso legal cinco pestañas, Cartera, Rentabilidad, Estrategias, Backtesting y Recomendaciones, en ese orden, y SHALL mostrar a la vez solo la vista de la pestaña activa, marcada visualmente y por accesibilidad, dejando en la cabecera únicamente la marca.

#### Scenario: Pestañas bajo el aviso legal
- **WHEN** la persona abre el dashboard
- **THEN** ve el aviso legal y justo debajo las pestañas Cartera, Rentabilidad, Estrategias, Backtesting y Recomendaciones, con Cartera activa mostrando la Watchlist y el control de carga

#### Scenario: Una vista por pestaña
- **WHEN** la persona pulsa la pestaña Rentabilidad
- **THEN** ve solo la vista de rentabilidad, deja de ver la Watchlist y el control de carga, la pestaña Rentabilidad aparece como activa y la página no se recarga

### Requirement: Cambio de pestaña
El sistema SHALL permitir cambiar de pestaña sin recargar la página con el ratón, con el teclado (flechas izquierda y derecha, Inicio y Fin) y con un enlace directo a la vista, de modo que el botón Atrás del navegador vuelva a la vista anterior.

#### Scenario: Navegación con el teclado
- **WHEN** la persona sitúa el foco en la pestaña activa y pulsa la flecha derecha
- **THEN** el foco y la vista pasan a la pestaña siguiente, y tras la última pestaña vuelve a la primera

#### Scenario: Enlace directo y botón Atrás
- **WHEN** la persona abre la dirección del dashboard con el destino de la vista de estrategias, y después pulsa el botón Atrás del navegador
- **THEN** ve primero la vista de estrategias con su pestaña activa y, al volver atrás, la vista que tenía antes

#### Scenario: Aviso legal en todas las vistas
- **WHEN** la persona cambia de una pestaña a otra
- **THEN** el aviso "Las señales son orientativas y no constituyen asesoramiento financiero" sigue visible sobre las pestañas

### Requirement: Vistas pendientes de las pestañas
El sistema SHALL mostrar en las pestañas Backtesting y Recomendaciones, mientras no estén construidas, una vista con el título de la sección y un mensaje de que estará disponible próximamente, sin errores ni controles que no funcionen.

#### Scenario: Backtesting pendiente
- **WHEN** la persona pulsa la pestaña Backtesting
- **THEN** ve el título "Backtesting" y el mensaje "Esta sección estará disponible próximamente"

#### Scenario: Recomendaciones pendiente
- **WHEN** la persona pulsa la pestaña Recomendaciones
- **THEN** ve el título "Recomendaciones" y el mensaje "Esta sección estará disponible próximamente"
