# Spec Delta

## ADDED Requirements

### Requirement: Parámetros admitidos de las estrategias
El sistema SHALL admitir en cada estrategia solo sus propios parámetros, como números enteros dentro de su rango, y SHALL rechazar con `400 Bad Request`, indicando el parámetro no válido, los valores fuera de rango y los parámetros que no pertenecen a la estrategia. Los rangos son: en `rsi`, periodo de 2 a 100, sobreventa de 1 a 50 y sobrecompra de 50 a 99; en `cruce-medias`, media corta de 2 a 200 y media larga de 3 a 400.

#### Scenario: Parámetro de otra estrategia
- **WHEN** el cliente envía `GET /api/estrategias/rsi/senales` con el parámetro `media_corta`
- **THEN** el sistema responde `400 Bad Request` indicando que `media_corta` no es un parámetro de la estrategia `rsi`

#### Scenario: Periodo por debajo del mínimo
- **WHEN** el cliente envía `GET /api/estrategias/rsi/senales` con periodo 1
- **THEN** el sistema responde `400 Bad Request` indicando que el periodo debe estar entre 2 y 100

#### Scenario: Límite superior admitido
- **WHEN** el cliente envía `GET /api/estrategias/rsi/senales` con periodo 100
- **THEN** el sistema responde `200 OK` y calcula las señales con RSI(100), que necesita 200 sesiones de histórico

#### Scenario: Catálogo con los rangos
- **WHEN** el cliente envía `GET /api/estrategias`
- **THEN** cada parámetro del catálogo incluye el mismo mínimo y máximo que el sistema aplica al validar

### Requirement: Fecha desde la que se mantiene la señal
El sistema SHALL calcular la fecha desde la que se mantiene la señal de un ticker como la de la primera sesión de la racha ininterrumpida de sesiones consecutivas con esa misma señal que termina en la sesión usada, sin contar las sesiones en las que el histórico no alcanza el mínimo, y SHALL contar la racha solo dentro del último año de sesiones más el histórico mínimo de la estrategia.

#### Scenario: Racha de la misma señal
- **WHEN** las señales de las últimas sesiones de un ticker son Mantener, Compra, Compra y Compra
- **THEN** la señal actual es Compra y la fecha desde la que se mantiene es la de la primera de las tres sesiones de Compra

#### Scenario: Cambio en la última sesión
- **WHEN** la señal de la sesión anterior era Mantener y la de la última sesión es Venta
- **THEN** la fecha desde la que se mantiene la señal es la de la última sesión

#### Scenario: Racha desde el primer cálculo
- **WHEN** la señal es Mantener en todas las sesiones en que el indicador se puede calcular dentro del último año
- **THEN** la fecha desde la que se mantiene la señal es la de la primera sesión en que se puede calcular, y no la de una sesión sin histórico suficiente
