import { useMemo } from 'react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import type { PuntoCurva } from './api';
import { COLORES } from '../../shared/ui/colores';
import { numeroDeCurva } from '../../shared/ui/formatoCurva';
import { type FilaDeCurva as Fila, unirCurvas } from './curvas';

function resumen(filas: Fila[], ticker: string | null): string {
  const ultima = filas[filas.length - 1];
  if (!ultima) return 'Curva base 100 de la cartera sin datos';
  const indice = ticker !== null && ultima.indice !== undefined ? ` y ${ticker} en ${numeroDeCurva(ultima.indice)}` : '';
  return `Curvas base 100 de la cartera${ticker ? ` y de ${ticker}` : ''}: la cartera termina en ${numeroDeCurva(ultima.cartera)}${indice}`;
}

/**
 * Curva base 100 de la cartera y del índice (design F5 de fe-03-estrategias), con Recharts.
 * Se distinguen por color, por trazo (la del índice, discontinua) y por la leyenda.
 */
export function GraficoCurvas({
  curva,
  curvaIndice,
  ticker,
}: {
  curva: PuntoCurva[];
  curvaIndice: PuntoCurva[] | null;
  ticker: string | null;
}) {
  const filas = useMemo(() => unirCurvas(curva, curvaIndice), [curva, curvaIndice]);
  const conIndice = ticker !== null && curvaIndice !== null;
  return (
    <figure className="grafico-curvas">
      <div role="img" aria-label={resumen(filas, conIndice ? ticker : null)}>
        <ResponsiveContainer width="100%" height={340} initialDimension={{ width: 800, height: 340 }}>
          <LineChart data={filas} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={COLORES.filete} vertical={false} />
            <XAxis dataKey="fecha" minTickGap={48} stroke={COLORES.tintaSuave} />
            <YAxis domain={['auto', 'auto']} width={56} stroke={COLORES.tintaSuave} />
            <Tooltip formatter={(valor) => numeroDeCurva(Number(valor))} />
            <Legend />
            <Line
              name="Cartera"
              dataKey="cartera"
              stroke={COLORES.tinta}
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
            {conIndice && (
              <Line
                name={ticker}
                dataKey="indice"
                stroke={COLORES.tintaSuave}
                strokeWidth={2}
                strokeDasharray="6 4"
                dot={false}
                isAnimationActive={false}
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
