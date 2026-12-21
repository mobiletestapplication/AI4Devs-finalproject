import { porcentaje, usd } from '../../shared/ui/formatoEs';
import type { Operacion } from './api';
import { AvisoIcono } from './AvisoIcono';
import { acciones, importe, numero } from './formato';

function TextoDeCantidad({ operacion, riesgo }: { operacion: Operacion; riesgo: number }) {
  const { cantidad_sugerida: n, capital_necesario: capital, peso_cartera: peso } = operacion;
  if (n === null || capital === null) return null;
  if (n === 0) {
    return (
      <>
        <dt>Cantidad sugerida</dt>
        <dd>
          0 acciones · {operacion.motivo_cantidad ?? 'el riesgo permitido no alcanza para una acción'}
        </dd>
      </>
    );
  }
  return (
    <>
      <dt>Cantidad sugerida</dt>
      <dd>
        {acciones(n)} · {importe(capital)}
        {peso !== null && ` (${porcentaje(peso)} de la cartera)`}
        <span className="rec__ayuda">
          Si salta el stop-loss, la pérdida sería de hasta el {numero(riesgo)} % de la cartera
        </span>
      </dd>
    </>
  );
}

/** Una operación recomendada (design R9): ticker, tipo, intensidad, motivo, niveles y avisos. */
export function FilaOperacion({ operacion, riesgo }: { operacion: Operacion; riesgo: number }) {
  const compra = operacion.tipo === 'Comprar';
  const antiguedad =
    operacion.antiguedad_sesiones === 0
      ? 'Señal de hoy'
      : `Señal de hace ${operacion.antiguedad_sesiones} ${operacion.antiguedad_sesiones === 1 ? 'sesión' : 'sesiones'}`;
  const fiscal = operacion.aviso_fiscal;
  const wash = operacion.aviso_wash_sale;
  return (
    <li className="rec">
      <div className="rec__cabecera">
        <strong className="rec__ticker">{operacion.ticker}</strong>
        <span className={`rec__etiqueta rec__etiqueta--${compra ? 'comprar' : 'vender'}`}>
          {operacion.tipo}
        </span>
        <meter
          className="rec__barra"
          min={0}
          max={100}
          value={operacion.intensidad}
          aria-label={`Intensidad de ${operacion.ticker}`}
          title={`Intensidad ${numero(operacion.intensidad)} de 100`}
        />
        <span className="rec__intensidad">Intensidad {numero(operacion.intensidad)}</span>
      </div>
      {(fiscal || wash) && (
      <div className="rec__avisos">
        {fiscal && (
          <AvisoIcono
            etiqueta={`Aviso fiscal de ${operacion.ticker}`}
            texto={`Una posición con ganancia pasaría a Long-Term a partir del ${fiscal.pasa_a_long_term_desde}`}
          />
        )}
        {wash && (
          <AvisoIcono
            etiqueta={`Aviso de wash sale de ${operacion.ticker}`}
            texto={`Venta con pérdida el ${wash.fecha_venta}; la compra ya no afectaría a partir del ${wash.sin_efecto_desde}`}
          />
        )}
      </div>
      )}
      <p className="rec__motivo">{operacion.motivo}</p>
      <dl className="rec__datos">
        <dt>Precio de referencia</dt>
        <dd>{usd(operacion.precio_referencia)}</dd>
        {compra && operacion.stop_loss !== null && (
          <>
            <dt>Stop-loss</dt>
            <dd>{usd(operacion.stop_loss)}</dd>
          </>
        )}
        {compra && operacion.objetivo !== null && (
          <>
            <dt>Objetivo</dt>
            <dd>{usd(operacion.objetivo)}</dd>
          </>
        )}
        {compra && <TextoDeCantidad operacion={operacion} riesgo={riesgo} />}
        {!compra && operacion.cantidad !== null && (
          <>
            <dt>Cantidad abierta</dt>
            <dd>{acciones(operacion.cantidad)}</dd>
          </>
        )}
        <dt>Antigüedad</dt>
        <dd>
          {antiguedad}
          {operacion.nueva && <span className="rec__nueva">Nueva</span>}
        </dd>
      </dl>
    </li>
  );
}
