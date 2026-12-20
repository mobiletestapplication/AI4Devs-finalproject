import { useId } from 'react';

import type { Twr } from './api';
import { porcentaje, puntos, tendenciaDeProporcion } from '../../shared/ui/formatoEs';
import './Rentabilidad.css';

const SIN_ANUALIZADA = 'No aplicable (periodo inferior a un año)';

function Indicador({ nombre, children }: { nombre: string; children: React.ReactNode }) {
  return (
    <div className="indicador">
      <dt>{nombre}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Tendencia({ proporcion, texto }: { proporcion: number; texto: string }) {
  return (
    <span className={`rendimiento rendimiento--${tendenciaDeProporcion(proporcion)}`}>{texto}</span>
  );
}

/**
 * Indicadores principales de la TWR y comparación con el índice de referencia (design F5 de
 * fe-03-estrategias). Sin datos del índice, la TWR de la cartera se muestra igualmente.
 */
export function PanelRentabilidad({ twr }: { twr: Twr }) {
  const id = useId();
  const indice = twr.indice;
  return (
    <section className="panel-rentabilidad" aria-labelledby={`${id}-titulo`}>
      <h2 id={`${id}-titulo`}>TWR de la cartera</h2>
      <dl className="indicadores">
        <Indicador nombre="TWR acumulada">
          <Tendencia proporcion={twr.twr_acumulada} texto={porcentaje(twr.twr_acumulada)} />
        </Indicador>
        <Indicador nombre="TWR anualizada">
          {twr.twr_anualizada === null ? (
            SIN_ANUALIZADA
          ) : (
            <Tendencia proporcion={twr.twr_anualizada} texto={porcentaje(twr.twr_anualizada)} />
          )}
        </Indicador>
        <Indicador nombre="Periodo">
          {twr.fecha_inicio} a {twr.fecha_fin}
        </Indicador>
      </dl>

      <details className="ayuda">
        <summary>¿Qué mide la TWR?</summary>
        <p>
          La TWR (rentabilidad ponderada en el tiempo) mide cuánto ha rendido la cartera sin que le
          afecten el momento ni el importe de cada compra y venta.
        </p>
      </details>

      {indice ? (
        <p className="comparacion">
          <span className="comparacion__indice">
            {indice.ticker}: {porcentaje(indice.twr_acumulada)}
          </span>{' '}
          <span
            className={`rendimiento rendimiento--${tendenciaDeProporcion(indice.diferencia_acumulada)}`}
            aria-label={`Diferencia frente a ${indice.ticker}: ${puntos(indice.diferencia_acumulada)}`}
          >
            {puntos(indice.diferencia_acumulada)}
          </span>{' '}
          <span className="comparacion__nota">
            Rendimiento del índice en el periodo y diferencia de la cartera frente a él, en puntos porcentuales
          </span>
        </p>
      ) : (
        <p className="comparacion comparacion--sin-indice">Índice de referencia no disponible</p>
      )}
    </section>
  );
}
