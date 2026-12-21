import { useId } from 'react';

import type { Posicion } from '../../shared/api/posiciones';
import { porcentajeConSigno, tendenciaDeValor, usd, usdConSigno } from '../../shared/ui/formatoEs';
import './Rentabilidad.css';
import { coste, totalizar } from './totales';

function SinPrecio({ motivo, id }: { motivo: string; id: string }) {
  return (
    <span className="sin-precio" tabIndex={0} title={motivo} aria-describedby={id}>
      —
      <span id={id} className="solo-lector">
        {motivo}
      </span>
    </span>
  );
}

function Rendimiento({ valor, texto }: { valor: number; texto: string }) {
  return <span className={`rendimiento rendimiento--${tendenciaDeValor(valor)}`}>{texto}</span>;
}

function notaSinPrecio(n: number): string {
  return n === 1
    ? '1 posición sin precio no incluida en el total'
    : `${n} posiciones sin precio no incluidas en el total`;
}

/**
 * Rendimiento por posición, abiertas y cerradas, con una fila final Total (design F4 de
 * fe-03-estrategias). El Total solo suma las posiciones con precio de referencia.
 */
export function TablaRendimiento({ posiciones }: { posiciones: Posicion[] }) {
  const idTabla = useId();
  const totales = totalizar(posiciones);
  return (
    <section className="rendimiento-posiciones" aria-labelledby={`${idTabla}-titulo`}>
      <h3 id={`${idTabla}-titulo`}>Rendimiento por posición</h3>
      <div className="rentabilidad__desplazable">
        <table className="tabla tabla--rendimiento">
          <caption className="solo-lector">Rendimiento de cada posición y total</caption>
          <thead>
            <tr>
              <th scope="col">Ticker</th>
              <th scope="col">Estado</th>
              <th scope="col" className="numerica">Coste de compra</th>
              <th scope="col" className="numerica">Precio de referencia</th>
              <th scope="col" className="numerica">Rendimiento USD</th>
              <th scope="col" className="numerica">Rendimiento %</th>
            </tr>
          </thead>
          <tbody>
            {posiciones.map((p, indice) => {
              const motivo = p.motivo ?? 'Precio no disponible';
              const sinPrecio = p.rendimiento_usd === null || p.rendimiento_pct === null;
              return (
                <tr key={`${p.ticker}-${indice}`}>
                  <th scope="row">{p.ticker}</th>
                  <td>{p.estado === 'abierta' ? 'Abierta' : 'Cerrada'}</td>
                  <td className="numerica">{usd(coste(p))}</td>
                  <td className="numerica">
                    {p.precio_referencia === null ? (
                      <SinPrecio motivo={motivo} id={`${idTabla}-${indice}-precio`} />
                    ) : (
                      usd(p.precio_referencia)
                    )}
                  </td>
                  <td className="numerica">
                    {sinPrecio || p.rendimiento_usd === null ? (
                      <SinPrecio motivo={motivo} id={`${idTabla}-${indice}-usd`} />
                    ) : (
                      <Rendimiento valor={p.rendimiento_usd} texto={usdConSigno(p.rendimiento_usd)} />
                    )}
                  </td>
                  <td className="numerica">
                    {sinPrecio || p.rendimiento_pct === null ? (
                      <SinPrecio motivo={motivo} id={`${idTabla}-${indice}-pct`} />
                    ) : (
                      <Rendimiento valor={p.rendimiento_pct} texto={porcentajeConSigno(p.rendimiento_pct)} />
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="fila-total">
              <th scope="row">Total</th>
              <td />
              <td className="numerica">{totales.incluidas > 0 ? usd(totales.coste) : '—'}</td>
              <td />
              <td className="numerica">
                {totales.incluidas > 0 ? (
                  <Rendimiento valor={totales.rendimientoUsd} texto={usdConSigno(totales.rendimientoUsd)} />
                ) : (
                  '—'
                )}
              </td>
              <td className="numerica">
                {totales.rendimientoPct !== null ? (
                  <Rendimiento
                    valor={totales.rendimientoPct}
                    texto={porcentajeConSigno(totales.rendimientoPct)}
                  />
                ) : (
                  '—'
                )}
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
      {totales.sinPrecio > 0 && <p className="rentabilidad__nota">{notaSinPrecio(totales.sinPrecio)}</p>}
    </section>
  );
}
