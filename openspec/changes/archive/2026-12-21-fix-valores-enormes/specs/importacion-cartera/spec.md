## ADDED Requirements

### Requirement: Importes máximos admitidos
El sistema SHALL rechazar con `422 Unprocessable Entity`, con su número de fila y sin modificar la cartera, una cantidad o un precio igual o superior a 1.000.000.000.000, cualquiera que sea su magnitud, y SHALL no responder nunca `500 Internal Server Error` por el tamaño de un número del fichero.

#### Scenario: Cantidad enorme
- **WHEN** la fila 3 tiene una cantidad de 1E+25
- **THEN** el sistema responde `422 Unprocessable Entity` con un error en la fila 3 que indica que el valor supera el máximo admitido, y la cartera anterior no se modifica

#### Scenario: Precio de compra enorme
- **WHEN** la fila 4 tiene un precio de compra de 1E+25
- **THEN** el sistema responde `422 Unprocessable Entity` con un error en la fila 4 que indica que el valor supera el máximo admitido, y la cartera anterior no se modifica
