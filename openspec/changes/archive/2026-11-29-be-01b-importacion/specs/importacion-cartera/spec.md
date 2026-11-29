# Spec Delta

## MODIFIED Requirements

### Requirement: Carga del fichero en pantalla
El sistema SHALL ofrecer a la persona un control para seleccionar un fichero `.xlsx` con un botón que abre el explorador de archivos de su equipo, o para arrastrarlo, mostrarle el resultado de la carga y, si ya existe una cartera, pedirle confirmación antes de sustituirla.

#### Scenario: Pantalla sin cartera
- **WHEN** la persona abre el dashboard sin haber importado ninguna cartera
- **THEN** ve un mensaje que la invita a cargar su fichero de posiciones y el control de carga

#### Scenario: Carga correcta
- **WHEN** la persona arrastra un fichero XLSX válido sobre el control de carga
- **THEN** ve un indicador de progreso, después un mensaje de éxito con el número de posiciones importadas, y la Watchlist se actualiza con la nueva cartera

#### Scenario: Carga con errores
- **WHEN** la persona carga un fichero con filas no válidas
- **THEN** ve la lista de errores con el número de fila y el motivo de cada uno, y la Watchlist sigue mostrando la cartera anterior

#### Scenario: Confirmación de sustitución
- **WHEN** ya existe una cartera y la persona selecciona un nuevo fichero
- **THEN** ve un aviso de que la cartera actual será sustituida y solo se importa el fichero si confirma

#### Scenario: Selección con el explorador de archivos
- **WHEN** la persona pulsa "Seleccionar fichero" y elige `cartera.xlsx` en el explorador de archivos de su equipo
- **THEN** el explorador solo le propone ficheros `.xlsx`, la pantalla muestra el nombre `cartera.xlsx` y el botón "Importar" queda disponible para enviarlo
