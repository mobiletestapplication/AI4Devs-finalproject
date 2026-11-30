import { useMemo, useState } from 'react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

import { COLORES } from '../../shared/ui/colores';
import { numeroDeCurva } from '../../shared/ui/formatoCurva';
import type { Fila } from './filas';
import { seriesDe, unirCurvas } from './series';

/**
 * Curvas base 100 superpuestas (design G4 de fe-04-backtesting). La leyenda son botones: cada
 * uno oculta o muestra su curva. Las líneas base son discontinuas y cada serie tiene su grosor.
 */
export function GraficoBacktest({ filas }: { filas: Fila[] }) {
  const series = useMemo(() => seriesDe(filas), [filas]);
  const datos = useMemo(() => unirCurvas(filas), [filas]);
  const [ocultas, setOcultas] = useState<ReadonlySet<string>>(new Set());
  const alternar = (id: string) =>
    setOcultas((previas) => {
      const siguientes = new Set(previas);
      if (!siguientes.delete(id)) siguientes.add(id);
      return siguientes;
    });
  return (
    <section className="grafico-curvas" aria-labelledby="titulo-curvas">
      <h3 id="titulo-curvas">Curvas de valor (base 100)</h3>
      <ul className="leyenda">
        {series.map((s) => (
          <li key={s.id}>
            <button type="button" className="leyenda__serie" aria-label={`Curva ${s.etiqueta}`} aria-pressed={!ocultas.has(s.id)} onClick={() => alternar(s.id)}>
              <svg width="28" height="10" aria-hidden="true">
                <line x1="0" y1="5" x2="28" y2="5" stroke={s.color} strokeWidth={s.ancho} {...(s.trazo ? { strokeDasharray: s.trazo } : {})} />
              </svg>
              {s.etiqueta}
            </button>
          </li>
        ))}
      </ul>
      <div role="img" aria-label={`Curvas base 100 de ${series.map((s) => s.etiqueta).join(', ')}`}>
        <ResponsiveContainer width="100%" height={360} initialDimension={{ width: 800, height: 360 }}>
          <LineChart data={datos} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={COLORES.filete} vertical={false} />
            <XAxis dataKey="fecha" minTickGap={48} stroke={COLORES.tintaSuave} />
            <YAxis domain={['auto', 'auto']} width={56} stroke={COLORES.tintaSuave} />
            <Tooltip formatter={(valor) => numeroDeCurva(Number(valor))} />
            {series.map((s) => (
              <Line
                key={s.id}
                name={s.etiqueta}
                dataKey={s.id}
                stroke={s.color}
                strokeWidth={s.ancho}
                {...(s.trazo ? { strokeDasharray: s.trazo } : {})}
                hide={ocultas.has(s.id)}
                dot={false}
                connectNulls
                isAnimationActive={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}
