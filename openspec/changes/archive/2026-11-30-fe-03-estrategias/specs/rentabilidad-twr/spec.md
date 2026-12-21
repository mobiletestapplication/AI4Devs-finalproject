# Spec Delta

## ADDED Requirements

### Requirement: Rendimiento por posición con total en pantalla
El sistema SHALL mostrar en la vista de rentabilidad una tabla con una fila por posición abierta y cerrada (ticker, estado, coste de compra, precio de referencia, Rendimiento USD y Rendimiento %) y una fila final "Total" con la suma del Rendimiento USD y su Rendimiento % sobre la suma del coste de compra, usando solo las posiciones con precio de referencia e indicando cuántas quedan fuera.

#### Scenario: Filas y total
- **WHEN** la cartera tiene una posición con coste de compra de 1.000 USD y rendimiento de +200 USD y otra con coste de 2.000 USD y rendimiento de −100 USD
- **THEN** la tabla muestra una fila por posición y una fila "Total" con +100,00 USD de Rendimiento USD y +3,33 % de Rendimiento %

#### Scenario: Abiertas y cerradas
- **WHEN** la cartera tiene posiciones abiertas y cerradas
- **THEN** la tabla incluye las dos clases, cada fila indica si está abierta o cerrada, y la fila "Total" suma ambas

#### Scenario: Posición sin precio fuera del total
- **WHEN** una posición abierta no tiene precio de referencia
- **THEN** su fila muestra `—` con el motivo en el precio y en los rendimientos, no entra en el total y bajo la tabla se lee "1 posición sin precio no incluida en el total"

#### Scenario: Colores del total
- **WHEN** el total es positivo o negativo
- **THEN** aparece en verde con signo `+` o en rojo con signo `−`, como el rendimiento de cada fila

#### Scenario: Sin cartera en la vista de rentabilidad
- **WHEN** no se ha importado ninguna cartera y la persona abre la vista de rentabilidad
- **THEN** ve un mensaje que la invita a cargar su fichero de posiciones desde la pestaña Cartera
