# Spec Delta

## ADDED Requirements

### Requirement: Cartera sin sesiones valoradas
El sistema SHALL responder `409 Conflict` a `GET /api/cartera/rentabilidad/twr`, indicando que no hay sesiones de mercado cerradas que valorar, cuando existe una cartera pero ninguna de sus compras tiene una sesión cerrada en esa fecha o después, porque no hay ninguna sesión incluida sobre la que calcular la rentabilidad.

#### Scenario: Compra posterior a la última sesión cerrada
- **WHEN** la única compra de la cartera es de hoy, la sesión de hoy todavía no ha cerrado y el cliente envía `GET /api/cartera/rentabilidad/twr`
- **THEN** el sistema responde `409 Conflict` indicando que no hay sesiones de mercado cerradas que valorar, y no responde una TWR de 0 %
