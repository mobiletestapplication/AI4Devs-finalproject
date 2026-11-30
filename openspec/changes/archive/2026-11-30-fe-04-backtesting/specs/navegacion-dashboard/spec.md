# Spec Delta

## ADDED Requirements

### Requirement: Vista pendiente de Recomendaciones
El sistema SHALL mostrar en la pestaña Recomendaciones, mientras no esté construida, una vista con el título de la sección y un mensaje de que estará disponible próximamente, sin errores ni controles que no funcionen.

#### Scenario: Recomendaciones sin construir
- **WHEN** la persona pulsa la pestaña Recomendaciones
- **THEN** ve el título "Recomendaciones" y el mensaje "Esta sección estará disponible próximamente"

## REMOVED Requirements

### Requirement: Vistas pendientes de las pestañas
**Reason**: Backtesting deja de estar pendiente con la sección de backtesting en pantalla; la única vista pendiente es Recomendaciones y pasa a su propio requisito.
**Migration**: El requisito "Vista pendiente de Recomendaciones" conserva el comportamiento de Recomendaciones; la pestaña Backtesting muestra la sección de backtesting (spec `backtesting`).
