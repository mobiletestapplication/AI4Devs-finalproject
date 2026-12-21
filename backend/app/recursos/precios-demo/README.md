# Precios de demostración

Datos **sintéticos** del proveedor de ficheros (`PROVEEDOR_PRECIOS=ficheros`), para la demo y los tests sin conexión. No son cotizaciones reales ni constituyen asesoramiento financiero.

- **Anclados al XLSX:** el cierre de cada ticker coincide con los precios de compra y de venta de la cartera en esas fechas (hoy, las posiciones del seed; con `--xlsx`, las de un fichero). Entre anclas, la serie es un puente browniano determinista.
- **Formato:** un `<SIMBOLO>.csv` por ticker (`fecha,apertura,maximo,minimo,cierre`), con los precios tal como se negociaron y sin ajustar. `BRK.B` se guarda como `BRK-B.csv`.
- **`splits.csv`** (`simbolo,fecha,proporcion`) está vacío: los precios del XLSX no se ajustan por splits, así que un split en la demo falsearía la valoración.
- **`SPY`**, el índice de referencia, no tiene anclas.

Se regeneran con `uv run python -m app.scripts.generar_precios_demo [--xlsx cartera.xlsx]`. Fuera de la demo (`PROVEEDOR_PRECIOS=yfinance`), todos los precios salen del proveedor real.
