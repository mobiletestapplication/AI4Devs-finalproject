import { useId } from 'react';

import { numeroDeCurva } from '../../shared/ui/formatoCurva';
import { porcentaje, tendenciaDeProporcion } from '../../shared/ui/formatoEs';
import type { Criterio, Metricas } from './api';
import type { Fila } from './filas';
import { CRITERIOS } from './ordenar';

type Formato = (m: Metricas) => number | null;

interface Columna {
  clave: string;
  titulo: string;
  ayuda: string;
  valor: Formato;
  texto: (n: number) => string;
  /** Clave de `metricas.motivos` con el porqué de un valor no disponible. */
  motivo?: string;
}

const COLUMNAS: Columna[] = [
  { clave: 'twr_acumulada', titulo: 'TWR acumulada', ayuda: 'Rentabilidad del periodo sin el efecto de las aportaciones.', valor: (m) => m.twr_acumulada, texto: porcentaje },
  { clave: 'twr_anualizada', titulo: 'TWR anualizada', ayuda: 'La TWR llevada a un año; solo con periodos de al menos un año.', valor: (m) => m.twr_anualizada, texto: porcentaje, motivo: 'twr_anualizada' },
  { clave: 'max_drawdown', titulo: 'Máx. drawdown', ayuda: 'La mayor caída desde un máximo hasta el mínimo siguiente.', valor: (m) => m.max_drawdown, texto: porcentaje },
  { clave: 'pct_ganadoras', titulo: '% aciertos', ayuda: 'Porcentaje de posiciones cerradas con ganancia.', valor: (m) => m.pct_ganadoras, texto: porcentaje, motivo: 'pct_ganadoras' },
  { clave: 'factor_beneficio', titulo: 'Factor de beneficio', ayuda: 'Ganancias totales entre pérdidas totales de las posiciones cerradas.', valor: (m) => m.factor_beneficio, texto: numeroDeCurva, motivo: 'factor_beneficio' },
  { clave: 'volatilidad', titulo: 'Volatilidad', ayuda: 'Dispersión de las rentabilidades diarias, anualizada.', valor: (m) => m.volatilidad_anualizada, texto: porcentaje, motivo: 'volatilidad_anualizada' },
  { clave: 'exposicion', titulo: 'Exposición', ayuda: 'Fracción media del valor que está invertida en acciones.', valor: (m) => m.exposicion, texto: porcentaje },
  { clave: 'sharpe', titulo: 'Sharpe', ayuda: 'Rentabilidad diaria media entre su volatilidad, anualizada, sin tasa libre de riesgo.', valor: (m) => m.sharpe, texto: numeroDeCurva, motivo: 'sharpe' },
  { clave: 'calmar', titulo: 'Calmar', ayuda: 'TWR anualizada entre el valor absoluto del máximo drawdown.', valor: (m) => m.calmar, texto: numeroDeCurva, motivo: 'calmar' },
  { clave: 'operaciones', titulo: 'Operaciones', ayuda: 'Compras y ventas ejecutadas.', valor: (m) => m.operaciones, texto: (n) => String(n) },
];

function SinValor({ motivo, id }: { motivo: string; id: string }) {
  return (
    <span className="sin-precio" tabIndex={0} title={motivo} aria-describedby={id}>
      —
      <span id={id} className="solo-lector">
        {motivo}
      </span>
    </span>
  );
}

function Celda({ fila, columna, id }: { fila: Fila; columna: Columna; id: string }) {
  if (fila.metricas === null) return <SinValor motivo={fila.motivo ?? 'No disponible'} id={id} />;
  const n = columna.valor(fila.metricas);
  if (n === null) {
    const motivo = (columna.motivo && fila.metricas.motivos[columna.motivo]) || 'No disponible';
    return <SinValor motivo={motivo} id={id} />;
  }
  const proporcional = columna.texto === porcentaje && columna.clave !== 'exposicion' && columna.clave !== 'volatilidad';
  return proporcional ? (
    <span className={`rendimiento rendimiento--${tendenciaDeProporcion(n)}`}>{columna.texto(n)}</span>
  ) : (
    <>{columna.texto(n)}</>
  );
}

/**
 * Comparativa de la cartera real, las estrategias y las líneas base (design G3 de
 * fe-04-backtesting). La primera fila con valor es la mejor y se marca con texto.
 */
export function TablaComparativa({
  filas,
  criterio,
  aplicado,
  alCambiarCriterio,
  detalle,
  alElegirDetalle,
}: {
  filas: Fila[];
  criterio: Criterio;
  aplicado: Criterio;
  alCambiarCriterio: (c: Criterio) => void;
  detalle: string | null;
  alElegirDetalle: (id: string) => void;
}) {
  const base = useId();
  const mejor = filas.find((f) => f.metricas !== null)?.id;
  return (
    <section aria-labelledby={`${base}-titulo`}>
      <h3 id={`${base}-titulo`}>Comparativa</h3>
      <p className="backtesting__orden">
        <label htmlFor={`${base}-orden`}>Ordenar por</label>{' '}
        <select id={`${base}-orden`} value={criterio} onChange={(e) => alCambiarCriterio(e.target.value as Criterio)}>
          {CRITERIOS.map((c) => (
            <option key={c.id} value={c.id}>
              {c.etiqueta}
            </option>
          ))}
        </select>
      </p>
      {aplicado !== criterio && (
        <p className="backtesting__nota" role="status">
          Ninguna fila tiene valor para este criterio; se ordena por TWR.
        </p>
      )}
      <div className="rentabilidad__desplazable">
        <table className="tabla tabla--comparativa">
          <caption className="solo-lector">Métricas de la cartera real, las estrategias y las líneas base</caption>
          <thead>
            <tr>
              <th scope="col">Fila</th>
              {COLUMNAS.map((c) => (
                <th key={c.clave} scope="col" className="numerica" title={c.ayuda}>
                  {c.titulo}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.id} className={f.id === mejor ? 'fila-mejor' : undefined}>
                <th scope="row">
                  {f.tipo === 'estrategia' ? (
                    <button
                      type="button"
                      className="enlace"
                      aria-pressed={detalle === f.id}
                      onClick={() => alElegirDetalle(f.id)}
                    >
                      {f.etiqueta}
                    </button>
                  ) : (
                    f.etiqueta
                  )}
                  {f.tipo === 'linea_base' && <span className="etiqueta-base">Línea base</span>}
                  {f.id === mejor && <span className="etiqueta-mejor">Mejor</span>}
                </th>
                {COLUMNAS.map((c) => (
                  <td key={c.clave} className="numerica">
                    <Celda fila={f} columna={c} id={`${base}-${f.id}-${c.clave}`} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details className="ayuda">
        <summary>¿Qué significa cada métrica?</summary>
        <dl>
          {COLUMNAS.map((c) => (
            <div key={c.clave}>
              <dt>{c.titulo}</dt>
              <dd>{c.ayuda}</dd>
            </div>
          ))}
        </dl>
      </details>
    </section>
  );
}
