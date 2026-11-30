# Spec Delta

## ADDED Requirements

### Requirement: Datos de la cartera insuficientes para el backtest
El sistema SHALL responder a `POST /api/backtests` con `422 Unprocessable Entity`, indicando los tickers afectados, cuando el proveedor de mercado no tiene ningún precio histórico para algún ticker de la cartera, y con `409 Conflict`, indicando que no hay sesiones de mercado cerradas que valorar, cuando ninguna compra de la cartera tiene una sesión cerrada en su fecha o después, sin simular ninguna estrategia en ninguno de los dos casos.

#### Scenario: Ticker sin histórico de precios
- **WHEN** el proveedor de mercado no tiene ningún precio histórico para el ticker `ZZZ` de la cartera y el cliente envía `POST /api/backtests`
- **THEN** el sistema responde `422 Unprocessable Entity` indicando `ZZZ` como ticker sin histórico

#### Scenario: Compra posterior a la última sesión cerrada
- **WHEN** la única compra de la cartera es de hoy, la sesión de hoy todavía no ha cerrado y el cliente envía `POST /api/backtests`
- **THEN** el sistema responde `409 Conflict` indicando que no hay sesiones de mercado cerradas que valorar
