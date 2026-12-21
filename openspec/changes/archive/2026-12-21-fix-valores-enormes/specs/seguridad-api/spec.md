## MODIFIED Requirements

### Requirement: Datos del proveedor de mercado como entrada no confiable
El sistema SHALL validar cada barra diaria que recibe del proveedor de mercado antes de guardarla o usarla, y SHALL descartar las barras con algún precio no numérico, no finito, no positivo o igual o superior a 1.000.000.000.000 USD, con el máximo menor que el mínimo, con una fecha posterior a la fecha actual o repetida, o de un ticker distinto del pedido. SHALL registrar cada descarte con el ticker, la fecha y el motivo, sin los valores recibidos, y SHALL no incluir nunca en sus respuestas texto procedente del proveedor.

#### Scenario: Cierre no positivo
- **WHEN** existe una posición abierta de `MSFT`, el proveedor devuelve para `MSFT` un cierre sin ajustar de 410,25 USD el 2025-03-06 y de −5 USD el 2025-03-07, y el cliente envía `GET /api/cartera/posiciones`
- **THEN** la posición de `MSFT` tiene como precio de referencia 410,25 USD con la fecha 2025-03-06

#### Scenario: Precio no numérico o no finito
- **WHEN** existe una posición abierta de `MSFT`, el proveedor devuelve un cierre de 410,25 USD el 2025-03-06 y un cierre `NaN` el 2025-03-07, y el cliente envía `GET /api/cartera/posiciones`
- **THEN** la posición de `MSFT` tiene como precio de referencia 410,25 USD con la fecha 2025-03-06

#### Scenario: Máximo menor que el mínimo
- **WHEN** existe una posición abierta de `MSFT`, el proveedor devuelve una barra válida el 2025-03-06 con cierre 410,25 USD y una barra el 2025-03-07 con máximo 400 USD y mínimo 405 USD, y el cliente envía `GET /api/cartera/posiciones`
- **THEN** la posición de `MSFT` tiene como precio de referencia 410,25 USD con la fecha 2025-03-06

#### Scenario: Fecha posterior a la fecha actual
- **WHEN** la fecha actual es el 2025-03-07, existe una posición abierta de `MSFT`, el proveedor devuelve un cierre de 412 USD el 2025-03-07 y otro de 999 USD el 2025-03-10, y el cliente envía `GET /api/cartera/posiciones`
- **THEN** la posición de `MSFT` tiene como precio de referencia 412 USD con la fecha 2025-03-07

#### Scenario: Datos de otro ticker
- **WHEN** existe una posición abierta de `MSFT`, el proveedor devuelve únicamente barras identificadas como `AAPL` al pedir `MSFT`, y el cliente envía `GET /api/cartera/posiciones`
- **THEN** la posición de `MSFT` se devuelve con precio de referencia y rendimiento vacíos y el motivo de que el precio no está disponible, y no muestra ningún precio de `AAPL`

#### Scenario: Mensaje del proveedor con marcado
- **WHEN** no hay datos de mercado en caché, el proveedor falla con el mensaje `<script>alert(1)</script> limit exceeded` y el cliente envía `GET /api/estrategias/rsi/senales`
- **THEN** el sistema responde `503 Service Unavailable` indicando que los datos de mercado no están disponibles, y el cuerpo no contiene ningún fragmento del mensaje del proveedor

#### Scenario: Precio enorme
- **WHEN** existe una posición abierta de `MSFT`, el proveedor devuelve un cierre de 410,25 USD el 2025-03-06 y un cierre de 1E+25 USD el 2025-03-07, y el cliente envía `GET /api/cartera/posiciones`
- **THEN** el sistema responde `200 OK` y la posición de `MSFT` tiene como precio de referencia 410,25 USD con la fecha 2025-03-06
