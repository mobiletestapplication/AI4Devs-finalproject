# Spec Delta

## ADDED Requirements

### Requirement: Resultado del backtest entre vistas
El sistema SHALL conservar el último resultado del backtest al cambiar de pestaña y volver, sin repetir el cálculo, y SHALL avisar de que el resultado ya no corresponde a la cartera cuando se importa una cartera nueva, sin borrarlo hasta que la persona lo ejecute de nuevo.

#### Scenario: Volver a la pestaña
- **WHEN** la persona ejecuta el backtest, cambia a la pestaña Estrategias y vuelve a Backtesting
- **THEN** ve el mismo resultado, sin indicador de progreso y sin una nueva ejecución

#### Scenario: Cartera cambiada
- **WHEN** la persona importa una cartera nueva después de ejecutar el backtest y abre la pestaña Backtesting
- **THEN** ve el resultado anterior con el aviso "La cartera ha cambiado desde este resultado; ejecútalo de nuevo" y el botón "Ejecutar backtest" disponible
