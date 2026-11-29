# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Inversores particulares y estudiantes de finanzas o trading que registran sus posiciones abiertas y cerradas en una hoja de Excel. Usan trAIde en local, en un ordenador de escritorio, para importar esa hoja y analizar su cartera simulada. Es un único usuario por instalación, sin cuentas.

## Product Purpose

Dar al inversor particular lo que su hoja de cálculo no le da:
- **su rendimiento real**, con la TWR (Time-Weighted Rate of Return), que aísla el efecto del momento y del importe de cada compra y venta, y que solo se anualiza en periodos de un año o más (criterio GIPS);
- **qué posiciones tributarían** a corto plazo (Short-Term) o a largo plazo (Long-Term) al venderse;
- **sus decisiones discrecionales frente a estrategias sistemáticas**, mediante señales por indicador, backtests y hasta 10 operaciones recomendadas.

El éxito es que la persona entienda su cartera con métricas estándar del sector y aprenda a contrastar sus decisiones. trAIde no le dice qué hacer con su dinero.

## Positioning

Parte del Excel que el inversor ya tiene, en lugar de pedirle que vuelva a teclear sus operaciones, y le devuelve métricas que una hoja de cálculo no calcula bien: TWR, clasificación fiscal Short-Term/Long-Term y backtests reproducibles sobre sus posiciones reales. Es un producto educativo: nunca ejecuta órdenes ni se conecta a un broker.

## Operating Context

- **Entrada:** un fichero `.xlsx` de hasta 5 MB y 10.000 filas, con las columnas `Ticker`, `Fecha de compra`, `Cantidad`, `Precio de compra` y, si la posición está cerrada, `Fecha de venta` y `Precio de venta`. Una fila es una posición. Cada importación válida sustituye a la anterior.
- **Datos de mercado:** cierres diarios de un proveedor gratuito (yfinance) o de ficheros locales en la demo sin conexión.
- **Ejecución:** solo en local, con Docker Compose. La aplicación se sirve desde `http://localhost:8080` y sus puertos se publican únicamente en `127.0.0.1`.

## Capabilities and Constraints

- **Funciones (F1-F5):** importación y Watchlist con Short-Term/Long-Term, rentabilidad TWR comparada con un índice de referencia (SPY), estrategias por indicador, backtesting con líneas base y métricas de riesgo, y operaciones recomendadas.
- **Fuera del alcance del MVP:** moneda distinta del USD, dividendos, splits del usuario, comisiones, saldo de efectivo, posiciones cortas y asignación FIFO de ventas a lotes.
- **Restricción técnica:** nginx sirve la interfaz con una CSP estricta (`default-src 'self'`, `style-src 'self'`, `font-src 'self'`, `img-src 'self' data:`). No hay estilos en línea, ni fuentes, scripts o imágenes de otros orígenes.
- **Datos del usuario:** el fichero no sale de su equipo, su nombre no se guarda y los errores nunca repiten más de 20 caracteres de una celda.
- **Vocabulario:** posición abierta o cerrada, precio de referencia, rendimiento, Short-Term y Long-Term, TWR, índice de referencia, estrategia, señal (Compra, Venta, Mantener), backtest y línea base.

## Brand Commitments

- **Nombre:** trAIde.
- **Idioma:** la interfaz está en castellano y los importes en USD, con el formato numérico español.
- **Voz:** técnica y concisa. Usa el lenguaje del sector, con las palabras mínimas, y dice qué ha pasado y qué hacer.
- **Aviso legal:** está siempre visible. "Las señales son orientativas y no constituyen asesoramiento financiero" acompaña a las señales y las recomendaciones, y "Las rentabilidades pasadas no garantizan rentabilidades futuras" acompaña al backtest.

## Evidence on Hand

- Las specs de comportamiento están en `openspec/specs/`. El readme describe las pantallas de cada feature en su sección 1.3.
- No hay logotipo, fotografías, testimonios ni clientes, y no deben inventarse.
- La cartera de ejemplo descargable (`cartera-ejemplo.xlsx`) llega con BE-08.

## Product Principles

1. **El dato manda.** Cada cifra muestra de dónde sale: su fecha, su motivo si no está disponible y la fecha de los datos de mercado.
2. **Educativo, nunca prescriptivo.** Las señales y las recomendaciones se presentan como material de estudio, con el aviso legal a la vista.
3. **Fallar con claridad.** Un fichero rechazado dice qué fila y qué campo fallan, y la cartera anterior no cambia.
4. **Local y privado.** Nada sale del equipo salvo las consultas de precios al proveedor de mercado.
