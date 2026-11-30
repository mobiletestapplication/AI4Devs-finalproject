import { useId, useState } from 'react';
import {
  Bar,
  BarChart,
  Cell,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import type { PeriodoTwr } from './api';
import { COLORES } from '../../shared/ui/colores';
import { porcentaje, puntos, tendenciaDeProporcion } from '../../shared/ui/formatoEs';

type Granularidad = 'mensual' | 'semanal';

const ID_TRAMA = 'trama-parcial';

function Valor({ proporcion, texto }: { proporcion: number; texto: string }) {
  return <span className={`rendimiento rendimiento--${tendenciaDeProporcion(proporcion)}`}>{texto}</span>;
}

function estado(p: PeriodoTwr): string {
  if (p.sin_inversion) return 'sin inversión';
  return p.parcial ? 'parcial' : '';
}

/**
 * TWR de cada mes o semana ISO en un gráfico de barras y en una tabla, con un selector
 * Mensual/Semanal (design F5 de fe-03-estrategias). Barras verdes y rojas según el signo,
 * con trama en los periodos parciales; los periodos sin inversión no llevan barra.
 */
export function PeriodosTwr({
  mensual,
  semanal,
  tickerIndice,
}: {
  mensual: PeriodoTwr[];
  semanal: PeriodoTwr[];
  tickerIndice: string | null;
}) {
  const id = useId();
  const [granularidad, setGranularidad] = useState<Granularidad>('mensual');
  const periodos = granularidad === 'mensual' ? mensual : semanal;
  const datos = periodos.map((p) => ({
    periodo: p.periodo,
    twr: p.twr === null ? null : Math.round(p.twr * 10000) / 100,
    parcial: p.parcial,
  }));
  return (
    <section className="periodos" aria-labelledby={`${id}-titulo`}>
      <h3 id={`${id}-titulo`}>TWR por periodo</h3>
      <fieldset className="filtro">
        <legend className="solo-lector">Granularidad</legend>
        {(['mensual', 'semanal'] as const).map((g) => (
          <label key={g} className="filtro__opcion">
            <input
              type="radio"
              name={`${id}-granularidad`}
              value={g}
              checked={granularidad === g}
              onChange={() => setGranularidad(g)}
            />
            {g === 'mensual' ? 'Mensual' : 'Semanal'}
          </label>
        ))}
      </fieldset>

      <figure className="grafico-barras">
        <div
          role="img"
          aria-label={`Barras de la TWR ${granularidad} con ${periodos.length} periodos; las barras con trama son periodos parciales`}
        >
          <ResponsiveContainer width="100%" height={300} initialDimension={{ width: 800, height: 300 }}>
            <BarChart data={datos} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
              <defs>
                <pattern id={ID_TRAMA} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                  <rect width="6" height="6" fill={COLORES.filete} />
                  <rect width="3" height="6" fill={COLORES.tinta} />
                </pattern>
              </defs>
              <CartesianGrid stroke={COLORES.filete} vertical={false} />
              <XAxis dataKey="periodo" minTickGap={24} stroke={COLORES.tintaSuave} />
              <YAxis width={56} tickFormatter={(v: number) => `${v} %`} stroke={COLORES.tintaSuave} />
              <Tooltip formatter={(v) => `${Number(v).toFixed(2)} %`} />
              <Bar dataKey="twr" isAnimationActive={false}>
                {datos.map((d) => (
                  <Cell
                    key={d.periodo}
                    data-parcial={d.parcial ? 'si' : undefined}
                    fill={d.parcial ? `url(#${ID_TRAMA})` : (d.twr ?? 0) >= 0 ? COLORES.sube : COLORES.baja}
                    stroke={(d.twr ?? 0) >= 0 ? COLORES.sube : COLORES.baja}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <figcaption className="grafico__leyenda">
          Verde: positivo · Rojo: negativo · Trama: periodo parcial
        </figcaption>
      </figure>

      <div className="rentabilidad__desplazable">
        <table className="tabla tabla--periodos">
          <caption className="solo-lector">TWR {granularidad === 'mensual' ? 'mensual' : 'semanal'}</caption>
          <thead>
            <tr>
              <th scope="col">Periodo</th>
              <th scope="col" className="numerica">TWR</th>
              {tickerIndice !== null && <th scope="col" className="numerica">{tickerIndice}</th>}
              {tickerIndice !== null && <th scope="col" className="numerica">Diferencia</th>}
              <th scope="col">Estado</th>
            </tr>
          </thead>
          <tbody>
            {periodos.map((p) => (
              <tr key={p.periodo}>
                <th scope="row">{p.periodo}</th>
                <td className="numerica">
                  {p.twr === null ? '—' : <Valor proporcion={p.twr} texto={porcentaje(p.twr)} />}
                </td>
                {tickerIndice !== null && (
                  <td className="numerica">{p.twr_indice === null ? '—' : porcentaje(p.twr_indice)}</td>
                )}
                {tickerIndice !== null && (
                  <td className="numerica">
                    {p.diferencia === null ? '—' : <Valor proporcion={p.diferencia} texto={puntos(p.diferencia)} />}
                  </td>
                )}
                <td>{estado(p)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
